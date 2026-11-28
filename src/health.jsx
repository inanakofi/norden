import React, { useId, useLayoutEffect, useRef, useState } from 'react';
import { Heartbeat, Plus } from '@phosphor-icons/react';
import { Button, Dialog, PageHeading } from './ui.jsx';
import { ConfirmRemove, Field, PrivatePage, PrivateTabs, RecordActions, usePrivateData } from './private-ui.jsx';
import { privateRequest } from './private-api.js';
import { fromKey, shortDate } from './dates.js';
import { daysBetween, plusDays, weekKeys } from './calendar.js';

const sections = ['Measurements', 'Medications', 'Cycle', 'Health guides'];
const metrics = ['Weight', 'Blood pressure', 'Blood glucose', 'BMI'];
const contexts = ['Unspecified', 'Fasting', 'Before meal', 'After meal', 'Bedtime'];
const units = { Weight: ['kg', 'lb'], 'Blood pressure': ['mmHg'], 'Blood glucose': ['mg/dL', 'mmol/L'] };
const formatted = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const valueText = (value) => formatted.format(value);
const fullDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' });
const monthName = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' });

export function Health({ auth, today }) {
  return <PrivatePage title="Health" description="A private journal for your readings and routines." auth={auth}>
    <HealthDetails auth={auth} today={today} />
  </PrivatePage>;
}

function HealthDetails({ auth, today }) {
  const [section, setSection] = useState('Measurements');
  const [doseDay, setDoseDay] = useState(today);
  const [model, setModel] = useState(null);
  const [alert, setAlert] = useState('');
  const [data, load, loadError] = usePrivateData('health?day=' + today + '&dose_day=' + doseDay, auth.refresh);
  const changes = { Measurements: ['measurement', 'Log measurement'], Medications: ['medication', 'Add medication'], Cycle: ['cycle', 'Log period'] };
  const edit = (kind, entry) => setModel({ kind, entry });
  const drop = (kind, entry, label = entry.name, detail) => setModel({ kind: 'delete', action: kind + '.delete', id: entry.id, label, detail });

  async function save(action, payload) {
    try {
      setAlert('');
      await privateRequest('health', auth.session.csrf, action, payload);
      await load();
    } catch (failure) {
      if (failure.status === 401) await auth.refresh();
      throw failure;
    }
  }
  async function quick(action, payload) {
    try { await save(action, payload); } catch (failure) { setAlert(failure.message); }
  }

  return <>
    <PageHeading title="Health" description="Your personal measurements, medications and cycle history.">
      {data && changes[section] && <Button icon={Plus} onClick={() => edit(changes[section][0])}>{changes[section][1]}</Button>}
    </PageHeading>
    {(alert || loadError) && <p className="inline-error" role="alert">{alert || loadError}</p>}
    {!data && (loadError ? <Button onClick={load}>Retry</Button> : <p role="status">Loading your health journal…</p>)}
    <PrivateTabs items={sections} current={section} onChange={setSection} label="Health journal views" />
    {section === 'Medications' && <div className="private-toolbar">
      <Field label="Dose date" name="dose_day" type="date" value={doseDay} max={today} required={false}
        onChange={(event) => { if (event.target.value) setDoseDay(event.target.value); }} />
    </div>}
    {data && <>
      {section === 'Measurements' && <Measurements data={data} today={today} edit={edit} drop={drop} />}
      {section === 'Medications' && <Medications data={data} today={today} day={doseDay} edit={edit} drop={drop} quick={quick} />}
      {section === 'Cycle' && <CycleJournal data={data} today={today} edit={edit} drop={drop} />}
      {section === 'Health guides' && <HealthGuides />}
    </>}
    {data && model?.kind === 'delete' && <ConfirmRemove record={model} onClose={() => setModel(null)}
      onSubmit={() => save(model.action, { id: model.id })} />}
    {data && model && model.kind !== 'delete' && <HealthForm model={model} data={data} today={today}
      save={save} close={() => setModel(null)} />}
  </>;
}

function displayValues(row, metric, height, weightUnit, glucoseUnit) {
  if (metric === 'Weight' || metric === 'BMI') {
    const kg = row.unit === 'lb' ? row.value * 0.45359237 : row.value;
    return [metric === 'BMI' ? kg / (height / 100) ** 2 : weightUnit === 'lb' ? kg / 0.45359237 : kg];
  }
  if (metric === 'Blood pressure') return [row.value, row.second_value];
  if (row.unit === glucoseUnit) return [row.value];
  return [glucoseUnit === 'mg/dL' ? row.value * 18.0182 : row.value / 18.0182];
}

function Measurements({ data, today, edit, drop }) {
  const [metric, setMetric] = useState('Weight');
  const [range, setRange] = useState('30');
  const [context, setContext] = useState('All readings');
  const [weightUnit, setWeightUnit] = useState('kg');
  const [glucoseUnit, setGlucoseUnit] = useState('mg/dL');
  const [expanded, setExpanded] = useState(false);
  const unit = { Weight: weightUnit, 'Blood glucose': glucoseUnit, 'Blood pressure': 'mmHg', BMI: 'kg/m²' }[metric];
  const cutoff = plusDays(today, 1 - Number(range));
  const series = metric === 'Blood pressure' ? ['Systolic', 'Diastolic'] : [metric];
  const rows = data.measurements.filter((row) => row.metric === (metric === 'BMI' ? 'Weight' : metric) &&
    (metric !== 'Blood glucose' || context === 'All readings' || row.context === context) && row.day >= cutoff && row.day <= today);
  const points = (metric === 'BMI' && !data.height_cm ? [] : [...rows].reverse()).map((row) => ({
    ...row, values: displayValues(row, metric, data.height_cm, weightUnit, glucoseUnit),
  }));
  return <>
    <section className="panel full-panel">
      <div className="private-row"><div><h2>Measurement trends</h2>
        <small>{data.height_cm ? 'Height ' + valueText(data.height_cm) + ' cm' : 'Set your height to calculate BMI.'}</small>
      </div><Button tone="secondary" onClick={() => edit('height')}>{data.height_cm ? 'Edit height' : 'Set height'}</Button></div>
      <div className="private-toolbar">
        <PrivateTabs label="Measurements to chart" items={metrics} current={metric} onChange={(value) => { setMetric(value); setExpanded(false); }} />
        <div className="private-actions">
          <Field label="Days shown" name="range" value={range} options={['7', '30', '90']} required={false} onChange={(event) => setRange(event.target.value)} />
          {metric === 'Weight' && <Field label="Unit" name="chart_unit" value={weightUnit} options={units.Weight} required={false} onChange={(event) => setWeightUnit(event.target.value)} />}
          {metric === 'Blood glucose' && <>
            <Field label="Unit" name="chart_unit" value={glucoseUnit} options={units['Blood glucose']} required={false} onChange={(event) => setGlucoseUnit(event.target.value)} />
            <Field label="Meal timing" name="filter" value={context} options={['All readings', ...contexts]} required={false} onChange={(event) => setContext(event.target.value)} />
          </>}
        </div>
      </div>
      {metric === 'BMI' && <p className="muted">BMI is one screening measure. Values use your saved height. <a href="https://www.cdc.gov/bmi/about/index.html">About BMI</a></p>}
      {points.length ? <TrendChart key={metric + range + context} points={points} cutoff={cutoff} today={today} series={series} unit={unit} />
        : <p className="private-empty">{metric === 'BMI' && !data.height_cm ? 'Add your height to see BMI.' : 'No readings in this date range.'}</p>}
    </section>
    <section className="panel full-panel">
      <h2>{metric === 'BMI' ? 'BMI history' : 'Reading history'}</h2>
      {!points.length ? <p className="muted">Entries will appear here as you log them.</p> : <ul className="private-list">
        {[...points].reverse().slice(0, expanded ? points.length : 10).map((row) => <li key={row.id} className="private-row">
          <div><strong>{row.values.map(valueText).join(' / ')} {unit}</strong>
            <small>{fullDate.format(fromKey(row.day))} · {row.time}{row.context ? ' · ' + row.context : ''}</small>
            {row.notes && <p>{row.notes}</p>}</div>
          <RecordActions name={'reading on ' + shortDate(row.day) + ' at ' + row.time}
            edit={() => edit('measurement', row)} remove={() => drop('measurement', row, 'reading')} />
        </li>)}
      </ul>}
      {points.length > 10 && <Button tone="secondary" onClick={() => setExpanded(!expanded)}>{expanded ? 'Show fewer readings' : 'Show all readings'}</Button>}
    </section>
  </>;
}

function TrendChart({ points, cutoff, today, series, unit }) {
  const titleId = useId();
  const chart = useRef(null);
  const [width, setWidth] = useState(650);
  useLayoutEffect(() => {
    const figure = chart.current;
    const measure = () => setWidth(Math.max(180, figure.clientWidth));
    measure();
    if (typeof ResizeObserver === 'undefined') {
      window.addEventListener('resize', measure);
      return () => window.removeEventListener('resize', measure);
    }
    const observer = new ResizeObserver(measure);
    observer.observe(figure);
    return () => observer.disconnect();
  }, []);

  const values = points.flatMap((row) => row.values);
  const high = values.reduce((maximum, value) => Math.max(maximum, value), -Infinity);
  const low = values.reduce((minimum, value) => Math.min(minimum, value), Infinity);
  const spread = (high - low) || Math.max(high * 0.2, 1);
  const min = Math.max(0, low - spread / 6);
  const max = high + spread / 6;
  const period = daysBetween(cutoff, today) + 1;
  const left = 58;
  const right = width - 10;
  const x = (row) => {
    const [hours, minutes] = row.time.split(':').map(Number);
    return left + (daysBetween(cutoff, row.day) + (hours * 60 + minutes) / 1440) / period * (right - left);
  };
  const y = (value) => 166 - ((value - min) / (max - min)) * 146;
  const ticks = Array.from({ length: 4 }, (_, index) => min + (max - min) * index / 3);
  const start = points[0].values;
  const last = points[points.length - 1].values;
  return <figure ref={chart} className="health-chart" aria-labelledby={titleId}>
    <figcaption id={titleId}>Trend from {shortDate(cutoff)} to {shortDate(today)} · {unit}</figcaption>
    <svg role="img" aria-label={series.join(' and ') + ' readings over time'} viewBox={`0 0 ${width} 200`}>
      {ticks.map((tick) => <g key={tick}>
        <line x1={left} x2={right} y1={y(tick)} y2={y(tick)} className="chart-gridline" />
        <text x={left - 8} y={y(tick) + 4} textAnchor="end">{valueText(tick)}</text>
      </g>)}
      {series.map((name, index) => <g className={'health-series series-' + index} key={name}>
        <polyline fill="none" points={points.map((row) => x(row) + ',' + y(row.values[index])).join(' ')} />
        {points.map((row) => <circle key={row.id} cx={x(row)} cy={y(row.values[index])} r={points.length > 60 ? 2 : 3.5}>
          <title>{shortDate(row.day)} {row.time} · {name} {valueText(row.values[index])} {unit}</title>
        </circle>)}
      </g>)}
      <text x={left} y="191">{shortDate(cutoff)}</text><text x={right} y="191" textAnchor="end">{shortDate(today)}</text>
    </svg>
    <ul className="chart-legend">{series.map((label, index) => <li key={label} className={'legend-' + index}>
      <strong>{label}</strong> {valueText(last[index])} {unit}
      {points.length > 1 && <span> · {last[index] - start[index] >= 0 ? '+' : ''}{valueText(last[index] - start[index])} since first reading</span>}
    </li>)}</ul>
  </figure>;
}

function Medications({ data, today, day, edit, drop, quick }) {
  const [busy, setBusy] = useState(false);
  const medsById = new Map(data.medications.map((row) => [row.id, row]));
  async function mark(action, data) {
    setBusy(true);
    try { await quick(action, data); } finally { setBusy(false); }
  }
  return <>
    <section className="panel full-panel">
      <h2>Medication schedule</h2>
      {!data.medications.length && <p className="muted">Add a medication to track its schedule and doses.</p>}
      <ul className="private-list">{data.medications.map((row) => <li key={row.id}>
        <div className="private-row"><div><strong>{row.name}</strong><small>{row.dose} · {row.active ? 'Active' : 'Inactive'}</small>
          {row.refill_day && <small>{row.refill_day < today ? 'Refill date passed' : row.refill_day <= plusDays(today, 7) ? 'Refill due soon' : 'Refill'} · {shortDate(row.refill_day)}</small>}
          {row.notes && <p>{row.notes}</p>}</div>
          <RecordActions name={row.name} edit={() => edit('medication', row)} remove={() => drop('medication', row, row.name,
            'This also deletes dose history for this medication. Set it inactive to keep that history.')} />
        </div>
        {row.active && <ul className="dose-list">{row.times.split(', ').map((time) => {
          const dose = (data.selected_doses || data.doses).find((entry) => entry.medication_id === row.id && entry.day === day && entry.time === time);
          return <li key={time} className="private-row">
            <span>{time}{dose ? ' · ' + dose.status : ''}</span>
            <div className="private-actions">{dose ? <Button tone="secondary" disabled={busy} onClick={() => mark('dose.undo', { id: row.id, day, time })}>Undo</Button>
              : ['Taken', 'Skipped'].map((status) => <Button key={status} tone="secondary" disabled={busy}
                onClick={() => mark('dose.mark', { id: row.id, day, time, status })}>{status === 'Taken' ? 'Mark taken' : 'Skip'}</Button>)}</div>
          </li>;
        })}</ul>}
      </li>)}</ul>
    </section>
    <section className="panel full-panel">
      <h2>Recent dose history</h2>
      {!data.doses.length ? <p className="muted">Dose check-offs appear here.</p> : <ul className="private-list">
        {data.doses.slice(0, 30).map((dose) => <li className="private-row" key={dose.medication_id + dose.day + dose.time}>
          <div><strong>{medsById.get(dose.medication_id)?.name}</strong><small>{fullDate.format(fromKey(dose.day))} · {dose.time}</small></div>
          <span>{dose.status}</span>
        </li>)}
      </ul>}
    </section>
  </>;
}

function CycleJournal({ data, today, edit, drop }) {
  const [month, setMonth] = useState(today.slice(0, 7));
  const first = month + '-01';
  const { estimates } = data;
  const within = (key, range) => range && range[0] <= key && key <= range[1];
  const keys = Array.from({ length: 42 }, (_, offset) => plusDays(weekKeys(first)[0], offset));
  return <>
    <section className="panel full-panel">
      <div className="private-row"><div><h2>{monthName.format(fromKey(first))}</h2><small>Your private cycle calendar</small></div>
        <Field name="cycle_month" label="Month" type="month" value={month} required={false} onChange={(event) => { if (event.target.value) setMonth(event.target.value); }} /></div>
      <div className="cycle-grid" role="group" aria-label="Cycle dates">
        {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((name) => <span key={name} className="cycle-weekday">{name}</span>)}
        {keys.map((key) => {
          const logged = data.cycles.some((row) => row.day <= key && key <= (row.end_day || row.day));
          const code = logged ? 'logged' : within(key, estimates.period) ? 'period' : within(key, estimates.ovulation) ? 'ovulation' :
            data.observations.some((row) => row.day === key) ? 'observation' : '';
          const label = { logged: 'Logged period', period: 'Estimated period', ovulation: 'Estimated ovulation',
            observation: 'Ovulation observation' }[code];
          return <span className="cycle-day" key={key} data-mark={code} data-outside={!key.startsWith(month) || undefined}
            title={fullDate.format(fromKey(key)) + (label ? ' · ' + label : '')}>
            <span className="visually-hidden">{fullDate.format(fromKey(key))}{label ? ', ' + label : ''}</span>
            <span aria-hidden="true">{Number(key.slice(-2))}{code && <small>{code === 'logged' ? 'P' : code === 'period' ? 'EP' : code === 'ovulation' ? 'EO' : 'O'}</small>}</span>
          </span>;
        })}
      </div>
      <p className="muted">P Logged period · EP Estimated period · EO Estimated ovulation · O Observation</p>
      {estimates.reason ? <p>{estimates.reason}</p> : <div className="private-summary cycle-estimates">
        <div><span>Estimated next period</span><strong>{estimates.period.map(shortDate).join(' to ')}</strong></div>
        <div><span>Estimated ovulation window</span><strong>{estimates.ovulation.map(shortDate).join(' to ')}</strong></div>
      </div>}
      <p className="muted">Calendar estimates are approximate, especially with irregular cycles. For contraception, use a method you can rely on. <a href="https://www.nhs.uk/contraception/methods-of-contraception/natural-family-planning/">NHS cycle guidance</a></p>
    </section>
    <section className="panel full-panel">
      <h2>Logged periods</h2>
      {!data.cycles.length && <p className="muted">Add the first day of your period to start tracking.</p>}
      <ul className="private-list">{[...data.cycles].reverse().map((row) => <li className="private-row" key={row.id}>
        <div><strong>{fullDate.format(fromKey(row.day))}{row.end_day ? ' to ' + shortDate(row.end_day) : ''}</strong>
          {row.symptoms && <p>{row.symptoms}</p>}</div>
        <RecordActions name={'period on ' + shortDate(row.day)} edit={() => edit('cycle', row)}
          remove={() => drop('cycle', row, 'period entry')} />
      </li>)}</ul>
    </section>
    <section className="panel full-panel">
      <div className="private-row"><h2>Ovulation observations</h2><Button tone="secondary" onClick={() => edit('ovulation')}>Log observation</Button></div>
      {!data.observations.length && <p className="muted">Keep notes about tests, temperature or other observations.</p>}
      <ul className="private-list">{data.observations.map((row) => <li className="private-row" key={row.id}>
        <div><strong>{row.kind}</strong><small>{fullDate.format(fromKey(row.day))}</small><p>{row.notes}</p></div>
        <RecordActions name={'observation on ' + shortDate(row.day)} edit={() => edit('ovulation', row)}
          remove={() => drop('ovulation', row, 'ovulation observation')} />
      </li>)}</ul>
    </section>
  </>;
}

function HealthForm({ model, data, today, save, close }) {
  const { kind, entry = {} } = model;
  const [metric, setMetric] = useState(entry.metric || 'Weight');
  const title = { height: 'Set your height', measurement: entry.id ? 'Edit measurement' : 'Log measurement',
    medication: entry.id ? 'Edit medication' : 'Add medication', cycle: entry.id ? 'Edit period' : 'Log period',
    ovulation: entry.id ? 'Edit observation' : 'Log ovulation observation' }[kind];
  return <Dialog title={title} onClose={close} onSubmit={(form) => save(kind + '.save', {
    ...Object.fromEntries(form), ...(entry.id && { id: entry.id }), ...(kind === 'medication' && { active: form.has('active') }),
  })}>
    {kind === 'height' && <Field label="Height in centimetres" name="height_cm" type="number" min="30" max="280" step="0.01"
      value={data.height_cm ?? ''} help="Leave empty to clear your saved height." required={false} />}
    {kind === 'measurement' && <>
      <Field label="Measurement" name="metric" options={metrics.slice(0, 3)} value={metric} onChange={(event) => setMetric(event.target.value)} />
      <div className="private-fields"><Field label="Date" name="day" type="date" value={entry.day || today} max={today} />
        <Field label="Time" name="time" type="time" value={entry.time || new Date().toTimeString().slice(0, 5)} /></div>
      <div key={metric} className="private-fields">
        <Field label={metric === 'Blood pressure' ? 'Systolic' : metric} name="value" type="number"
          min={metric === 'Blood pressure' ? '1' : '0.01'} step={metric === 'Blood pressure' ? '1' : '0.01'}
          value={entry.metric === metric ? entry.value : ''} />
        {metric === 'Blood pressure' && <Field label="Diastolic" name="second_value" type="number" min="1" step="1" value={entry.second_value ?? ''} />}
        <Field label="Unit" name="unit" options={units[metric]} value={entry.metric === metric ? entry.unit : units[metric][0]} />
        {metric === 'Blood glucose' && <Field label="Meal timing" name="context" options={contexts} value={entry.context || contexts[0]} />}
      </div>
      <Field label="Notes" name="notes" type="textarea" value={entry.notes} required={false} />
    </>}
    {kind === 'medication' && <>
      <Field label="Medication name" name="name" maxLength={100} value={entry.name} />
      <Field label="Prescribed dose" name="dose" maxLength={140} value={entry.dose} />
      <Field label="Daily times" name="times" maxLength={160} value={entry.times || '08:00'} help="Use 24-hour time, separated by commas, for example 08:00, 20:00." />
      <Field label="Refill date" name="refill_day" type="date" value={entry.refill_day} required={false} />
      <label className="private-checkbox"><input name="active" type="checkbox" defaultChecked={entry.active !== 0} /> Active medication</label>
      <Field label="Notes" name="notes" type="textarea" value={entry.notes} required={false} />
    </>}
    {kind === 'cycle' && <>
      <Field label="Period start" name="day" type="date" value={entry.day || today} max={today} />
      <Field label="Period end" name="end_day" type="date" value={entry.end_day} max={today} required={false} />
      <Field label="Symptoms or notes" name="symptoms" type="textarea" value={entry.symptoms} required={false} />
    </>}
    {kind === 'ovulation' && <>
      <Field label="Observation date" name="day" type="date" value={entry.day || today} max={today} />
      <Field label="Type" name="kind" options={['Ovulation test', 'Temperature', 'Other observation']} value={entry.kind || 'Ovulation test'} />
      <Field label="Result or notes" name="notes" type="textarea" value={entry.notes} />
    </>}
  </Dialog>;
}

function HealthGuides() {
  return <section className="panel full-panel">
    <div className="private-row"><h2>Everyday health and movement</h2><Heartbeat size={28} aria-hidden="true" /></div>
    <ul className="private-list guide-list">
      <li><h3>Take consistent blood pressure readings</h3><p>Sit quietly, support your arm, and write down both numbers and the time. Follow the instructions for your monitor.</p>
        <a href="https://www.heart.org/en/health-topics/high-blood-pressure/understanding-blood-pressure-readings/monitoring-your-blood-pressure-at-home">American Heart Association instructions</a></li>
      <li><h3>Capture the context of glucose readings</h3><p>Record whether you checked before or after a meal and add notes about anything unusual, such as activity or feeling unwell.</p>
        <a href="https://www.cdc.gov/diabetes/diabetes-testing/monitoring-blood-sugar.html">CDC monitoring guide</a></li>
      <li><h3>Walk at a comfortable pace</h3><p>Start with a short, easy walk on a level route. Build up the time gradually as it becomes comfortable.</p>
        <a href="https://www.who.int/news-room/fact-sheets/detail/physical-activity">WHO physical activity guidance</a></li>
      <li><h3>Practise sit-to-stand</h3><p>Use a stable chair. Sit toward the front with feet flat, lean slightly forward, stand, then sit down slowly. Move at a comfortable pace.</p>
        <a href="https://www.nhs.uk/live-well/exercise/strength-exercises/">NHS illustrated strength exercises</a></li>
      <li><h3>Try a wall press-up</h3><p>Stand facing a wall with hands around shoulder height. Bend your elbows to move closer to the wall, then gently press away.</p>
        <a href="https://www.nhs.uk/live-well/exercise/strength-exercises/">NHS illustrated wall press-up</a></li>
    </ul>
  </section>;
}
