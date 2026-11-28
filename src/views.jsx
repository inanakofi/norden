import React, { useState } from 'react';
import {
  ArrowClockwise, ArrowRight, Basket, Broadcast, CalendarBlank, CaretLeft, CaretRight, Check, CheckCircle,
  Clock, CookingPot, DotsThree, ForkKnife, Leaf, ListChecks, PencilSimple, Plus, Printer,
  Sun, Trash, WifiHigh, Wrench,
} from '@phosphor-icons/react';
import { addDays, dateKey, dueLabel, fromKey, longDate, shortDate, shortTime, timeStamp, weekDay, weekDays } from './dates.js';
import { AISLES, Button, CardHeader, Checks, Empty, IconButton, OnlineStatus, PageHeading, TextLink } from './ui.jsx';
import { effectiveDue } from './calendar.js';
import { ChoreActions } from './household.jsx';

const recipeIcons = { leaf: Leaf, sun: Sun, clay: CookingPot };
const deviceIcons = { Router: Broadcast, Printer, Service: WifiHigh, Other: Broadcast };

export function RecipeMark({ recipe, size = 25 }) {
  const Icon = recipeIcons[recipe.style] || CookingPot;
  return <span className={`recipe-mark recipe-${recipe.style}`}><Icon size={size} aria-hidden="true" /></span>;
}

export function Overview({ data, today, open, act, refreshNetwork, checking, auth }) {
  const upcoming = data.chores.filter((chore) => !chore.finished);
  const dueToday = upcoming.filter((chore) => effectiveDue(chore) <= today);
  const todayMeals = data.meals.filter((meal) => meal.day === today);
  const dinner = todayMeals.find((meal) => meal.slot === 'Dinner');
  const recipe = dinner && data.recipes.find((entry) => entry.id === dinner.recipe_id);
  const groceryRemaining = data.groceries.filter((item) => !item.done).length;
  const online = data.devices.filter((device) => device.status === 'online').length;
  const week = weekDays(0, today);
  const mealCount = data.meals.filter(({ day }) => day >= dateKey(week[0]) && day <= dateKey(week[6])).length;

  return <>
    <PageHeading title="Home overview">
      <Button icon={Plus} onClick={() => open({ kind: 'quick' })}>Quick add</Button>
      {auth.session?.user && <Button tone="secondary" onClick={() => auth.logExpense()}>Add expense</Button>}
    </PageHeading>
    <div className="overview-hero">
      <section className="hero" aria-labelledby="week-title">
        <img className="hero-photo" src="/norden-kitchen.webp" alt="" width="1280" height="853" fetchPriority="high" />
        <div className="hero-content">
          <h2 id="week-title">Your week at home.</h2>
          <span className="hero-date">{shortDate(dateKey(week[0]))} to {shortDate(dateKey(week[6]))}</span>
          <p>{mealCount} {mealCount === 1 ? 'meal' : 'meals'} planned, {dueToday.length} {dueToday.length === 1 ? 'chore' : 'chores'} due.</p>
          <a className="hero-link" href="#meals">Plan the week <ArrowRight size={17} aria-hidden="true" /></a>
        </div>
      </section>
      <article className="today-card">
        <div className="today-date">
          <span className="today-day">{fromKey(today).getDate()}</span>
          <div><h2><a className="quiet-link" href="#today">Today</a></h2><p>{longDate(fromKey(today))}</p></div>
          <CalendarBlank size={24} aria-hidden="true" />
        </div>
        <div className="today-event">
          <span className="today-symbol"><ForkKnife size={18} aria-hidden="true" /></span>
          <div><span>Dinner</span><strong>{recipe?.name || 'Nothing planned'}</strong></div>
        </div>
        <div className="today-event">
          <span className="today-symbol"><ListChecks size={18} aria-hidden="true" /></span>
          <div><span>Chores</span><strong>{dueToday.length ? `${dueToday.length} to do` : 'All caught up'}</strong></div>
        </div>
      </article>
    </div>
    <div className="section-heading"><h2>Household</h2></div>
    <div className="dashboard-grid">
      <article className="panel grocery-card">
        <CardHeader icon={Basket} title="Grocery list" route="groceries" />
        <p className="card-summary">{groceryRemaining ? `${groceryRemaining} still to buy` : 'All items checked off'}</p>
        {data.groceries.length ? <div className="compact-groceries">
          {data.groceries.slice(0, 4).map((item) => <Checks key={item.id} item={item}
            onChange={(done) => act('grocery.toggle', { id: item.id, done })} />)}
        </div> : <Empty title="The list is empty." />}
        <button className="subtle-action" type="button" onClick={() => open({ kind: 'grocery' })}>
          <Plus size={17} aria-hidden="true" /> Add item
        </button>
      </article>
      <article className="panel chores-card">
        <CardHeader icon={ListChecks} title="Chores & maintenance" route="chores" />
        <p className="card-summary">{dueToday.length ? `${dueToday.length} due now` : 'Nothing due today'}</p>
        {upcoming.length ? <ul className="preview-list">
          {upcoming.slice(0, 3).map((chore) => <li key={chore.id}>
            <IconButton icon={Check} label={`Complete ${chore.name}`} className="complete-icon"
              onClick={() => act('chore.complete', { id: chore.id, due: chore.due, day: today }, 'Chore recorded.')} />
            <span>{chore.name}</span><small className={effectiveDue(chore) <= today ? 'due-now' : ''}>{dueLabel(effectiveDue(chore), today)}</small>
          </li>)}
        </ul> : <Empty title="No upcoming chores." />}
        <button className="subtle-action" type="button" onClick={() => open({ kind: 'chore' })}>
          <Plus size={17} aria-hidden="true" /> Add chore
        </button>
      </article>
      <article className="panel meal-card">
        <CardHeader icon={CookingPot} title="Meals & recipes" route="meals" />
        {recipe ? <div className="tonight">
          <RecipeMark recipe={recipe} size={34} />
          <div><span>Tonight</span><h3>{recipe.name}</h3><p>{recipe.minutes} min · Serves {recipe.servings}</p></div>
          <IconButton icon={ArrowRight} label={`View ${recipe.name}`} onClick={() => open({ kind: 'recipe-detail', item: recipe })} />
        </div> : <Empty title="Dinner is open." action="Plan a meal" onAction={() => open({ kind: 'meal', day: today })} />}
        <TextLink route="meals">Recipes & weekly plan</TextLink>
      </article>
      {data.monitor_lan !== false && <article className="panel network-card">
        <CardHeader icon={WifiHigh} title="Home network" route="network" />
        <p className="card-summary">{online} of {data.devices.length} reachable</p>
        <ul className="network-preview">
          {data.devices.slice(0, 3).map((device) => <li key={device.id}>
            <span>{device.name}</span><OnlineStatus status={device.status} compact />
          </li>)}
        </ul>
        <button className="subtle-action" type="button" onClick={refreshNetwork} disabled={checking}>
          <ArrowClockwise size={17} aria-hidden="true" /> {checking ? 'Checking…' : 'Check devices'}
        </button>
      </article>}
    </div>
  </>;
}

export function Groceries({ data, open, act, today }) {
  const [filter, setFilter] = useState('All');
  const items = data.groceries;
  const done = items.filter((item) => item.done).length;
  const visible = items.filter((item) => filter === 'All' || (filter === 'Checked' ? item.done : !item.done));
  const aisles = AISLES.filter((aisle) => visible.some((item) => item.aisle === aisle));

  return <>
    <PageHeading title="Grocery list" description={`${items.length - done} to buy, ${done} checked off`}>
      <a className="button button-secondary" href="#shopping"><Basket size={18} aria-hidden="true" /> Shopping mode</a>
      <Button icon={Plus} onClick={() => open({ kind: 'grocery' })}>Add item</Button>
    </PageHeading>
    <section className="panel full-panel" aria-label="Shared groceries">
      <div className="panel-toolbar">
        <Filters values={['All', 'To buy', 'Checked']} value={filter} change={setFilter} label="Filter groceries" />
        {done > 0 && <Button tone="quiet" icon={Trash} onClick={() => open({
          kind: 'confirm', title: 'Clear checked items?', text: 'This removes the items you already checked off.',
          action: 'grocery.clear', data: { day: today }, message: 'Checked items cleared.',
        })}>Clear checked</Button>}
      </div>
      {aisles.length ? <div className="grocery-groups">
        {aisles.map((aisle) => <section className="grocery-group" key={aisle}>
          <h2>{aisle}</h2>
          {visible.filter((item) => item.aisle === aisle).map((item) => <div className="grocery-row" key={item.id}>
            <Checks item={item} onChange={(updated) => act('grocery.toggle', { id: item.id, done: updated })} />
            <IconButton icon={PencilSimple} label={`Edit ${item.name}`} onClick={() => open({ kind: 'grocery', item })} />
            <IconButton icon={Trash} label={`Remove ${item.name}`} onClick={() => open({
              kind: 'confirm', title: `Remove ${item.name}?`, text: 'This removes the item from your shared list.',
              action: 'grocery.delete', data: { id: item.id }, message: 'Item removed.',
            })} />
          </div>)}
        </section>)}
      </div> : <Empty icon={Basket} title={items.length ? 'No items match this filter.' : 'Your list is empty.'}>
        {items.length ? 'Choose another filter to see your items.' : 'Add an item or send ingredients from a recipe.'}
      </Empty>}
    </section>
  </>;
}

function Filters({ values, value, change, label }) {
  return <div className="filters" role="group" aria-label={label}>
    {values.map((option) => <button type="button" key={option} aria-pressed={option === value}
      onClick={() => change(option)}>{option}</button>)}
  </div>;
}

export function Meals({ data, today, open }) {
  const [offset, setOffset] = useState(0);
  const days = weekDays(offset, today);
  return <>
    <PageHeading title="Meals & recipes" description="Plan the week and add ingredients to the shared list.">
      <a className="button button-secondary" href="#recipes">Browse catalog</a>
      <Button icon={Plus} onClick={() => open({ kind: 'recipe' })}>Save recipe</Button>
    </PageHeading>
    <section className="panel full-panel week-panel" aria-labelledby="weekly-plan">
      <div className="panel-toolbar">
        <div><h2 id="weekly-plan">Weekly plan</h2><p>{shortDate(dateKey(days[0]))} to {shortDate(dateKey(days[6]))}</p></div>
        <div className="week-controls">
          {offset !== 0 && <Button tone="quiet" onClick={() => setOffset(0)}>This week</Button>}
          <IconButton icon={CaretLeft} label="Previous week" onClick={() => setOffset(offset - 1)} />
          <IconButton icon={CaretRight} label="Next week" onClick={() => setOffset(offset + 1)} />
        </div>
      </div>
      <div className="week-grid">
        {days.map((day) => {
          const key = dateKey(day);
          const entries = data.meals.filter((meal) => meal.day === key);
          return <section key={key} className={`week-date${key === today ? ' week-today' : ''}${entries.length ? ' week-date-planned' : ''}`}>
            <div className="week-date-heading"><h3>{weekDay(day)}</h3><span>{day.getDate()}</span></div>
            <div className="week-meals">
              {entries.map((meal) => {
                const recipe = data.recipes.find((entry) => entry.id === meal.recipe_id);
                return recipe && <button type="button" key={meal.id} className={`meal-slot recipe-${recipe.style}`}
                  onClick={() => open({ kind: 'meal-detail', item: meal, recipe })}>
                  <small>{meal.slot}</small><strong>{recipe.name}</strong>
                </button>;
              })}
            </div>
            <button className="week-add" type="button" onClick={() => open({ kind: 'meal', day: key })}
              aria-label={`Plan a meal for ${longDate(day)}`}><Plus size={16} aria-hidden="true" /> Plan</button>
          </section>;
        })}
      </div>
    </section>
    <div className="section-heading"><h2>Recipe library</h2><span>{data.recipes.length} saved</span></div>
    {data.recipes.length ? <div className="recipes-grid">
      {data.recipes.map((recipe) => <article className="panel recipe-card" key={recipe.id}>
        <div className={`recipe-art recipe-${recipe.style}`}><RecipeMark recipe={recipe} size={49} /></div>
        <header><h3>{recipe.name}</h3><IconButton icon={ArrowRight} label={`View ${recipe.name}`}
          onClick={() => open({ kind: 'recipe-detail', item: recipe })} /></header>
        <p>{recipe.minutes} min · Serves {recipe.servings}</p>
      </article>)}
    </div> : <div className="panel"><Empty icon={CookingPot} title="No recipes saved.">Save a recipe to add it to your plan.</Empty></div>}
  </>;
}

export function Chores({ data, today, open, act }) {
  const [filter, setFilter] = useState('Upcoming');
  const [assignee, setAssignee] = useState('');
  const [older, setOlder] = useState([]);
  const [endReached, setEndReached] = useState(false);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const activeChores = data.chores.filter((chore) => !chore.finished);
  const people = [...new Set(activeChores.map((chore) => chore.assignee).filter(Boolean))].sort();
  const chores = activeChores.filter((chore) => !assignee || !people.includes(assignee) || chore.assignee === assignee);
  const history = [...new Map([...data.history, ...older].map((entry) => [entry.id, entry])).values()]
    .sort((first, second) => second.id - first.id);

  async function loadOlder() {
    setLoadingHistory(true);
    setHistoryError('');
    try {
      const response = await fetch(`/api/history?before=${history.at(-1).id}`, { cache: 'no-store' });
      if (!response.ok) throw new Error('Couldn’t load older history.');
      const next = (await response.json()).history;
      setOlder((entries) => [...entries, ...next]);
      setEndReached(next.length < 100);
    } catch {
      setHistoryError('Couldn’t load older history. Try again.');
    } finally {
      setLoadingHistory(false);
    }
  }

  return <>
    <PageHeading title="Chores & maintenance" description="Keep track of what’s due and what’s been done.">
      <Button icon={Plus} onClick={() => open({ kind: 'chore' })}>Add chore</Button>
    </PageHeading>
    <section className="panel full-panel" aria-label="Household chores">
      <div className="panel-toolbar"><Filters values={['Upcoming', 'History']} value={filter} change={setFilter} label="Chore view" />
        {filter === 'Upcoming' && people.length > 0 && <label className="assignee-filter">Assignee
          <select value={people.includes(assignee) ? assignee : ''} onChange={(event) => setAssignee(event.target.value)}>
            <option value="">Everyone</option>{people.map((person) => <option key={person} value={person}>{person}</option>)}
          </select>
        </label>}
      </div>
      {filter === 'Upcoming' && (chores.length ? <ul className="detail-list">
        {chores.map((chore) => <li className="chore-row" key={chore.id}>
          <span className="card-icon"><Wrench size={19} aria-hidden="true" /></span>
          <div className="detail-primary"><h2>{chore.name}</h2>
            <p>{chore.category}{chore.repeat_days > 0 ? ` · Every ${chore.repeat_days} days` : ''}</p>
            {chore.assignee && <p>Assigned to {chore.assignee}</p>}
            {chore.notes && <p>{chore.notes}</p>}
          </div>
          <span className={`due-tag ${effectiveDue(chore) <= today ? 'due-now' : ''}`}><Clock size={15} aria-hidden="true" />
            {dueLabel(effectiveDue(chore), today)}{chore.snoozed_until ? ' · Snoozed' : ''}</span>
          <ChoreActions chore={chore} today={today} open={open} act={act}>
            <IconButton icon={PencilSimple} label={`Edit ${chore.name}`} onClick={() => open({ kind: 'chore', item: chore })} />
          </ChoreActions>
        </li>)}
      </ul> : <Empty icon={ListChecks} title="Nothing is due.">New chores and reminders will appear here.</Empty>)}
      {filter === 'History' && (history.length ? <>
        <ol className="detail-list">
          {history.map((entry) => <li key={entry.id}>
            <span className="card-icon"><CheckCircle size={20} aria-hidden="true" /></span>
            <div className="detail-primary"><h2>{entry.name}</h2>
              <p>{entry.outcome === 'skipped' ? 'Skipped' : 'Completed'} · Scheduled for {shortDate(entry.due)}
                {entry.assignee ? ` · ${entry.assignee}` : ''}</p></div>
            <time dateTime={entry.completed_at}>{timeStamp(entry.completed_at)}</time>
          </li>)}
        </ol>
        {data.history.length >= 100 && !endReached && <div className="history-actions">
          <Button tone="secondary" disabled={loadingHistory} onClick={loadOlder}>{loadingHistory ? 'Loading…' : 'Show older'}</Button>
          {historyError && <p className="inline-error" role="alert">{historyError}</p>}
        </div>}
      </> : <Empty icon={CheckCircle} title="No completions yet.">Mark a chore done to start its history.</Empty>)}
    </section>
  </>;
}

export function Network({ data, open, refreshNetwork, checking, serverName }) {
  if (data.monitor_lan === false) return <PageHeading title="Home network" description="Local network monitoring is disabled on this server." />;
  const checks = data.devices.map((device) => device.checked_at).filter(Boolean).sort();
  const checked = checks.at(-1);
  const reachable = data.devices.filter((device) => device.status === 'online').length;
  return <>
    <PageHeading title="Home network" description={checked
      ? `${reachable} of ${data.devices.length} reachable. Last checked at ${shortTime(checked)}.`
      : 'Waiting for the first check.'}>
      <Button tone="secondary" icon={ArrowClockwise} onClick={refreshNetwork} disabled={checking}>{checking ? 'Checking…' : 'Check now'}</Button>
      <Button icon={Plus} onClick={() => open({ kind: 'device' })}>Add device</Button>
    </PageHeading>
    <div className="devices-grid">
      {data.devices.map((device) => {
        const Icon = deviceIcons[device.kind] || WifiHigh;
        return <article className="panel device-card" key={device.id}>
          <header><span className="card-icon"><Icon size={22} aria-hidden="true" /></span>
            {!device.builtin && <IconButton icon={DotsThree} label={`Edit ${device.name}`} onClick={() => open({ kind: 'device', item: device })} />}
          </header>
          <h2>{device.name}</h2>
          <p className="device-address">{device.address}{device.port ? `:${device.port}` : ' · Ping'}</p>
          <div className="device-footer"><OnlineStatus status={device.status} />
            {device.latency != null && <span>{device.latency} ms</span>}</div>
        </article>;
      })}
      {!data.devices.some((device) => device.kind === 'Printer') && <article className="panel device-card device-placeholder">
        <span className="card-icon"><Printer size={22} aria-hidden="true" /></span>
        <h2>Printer</h2><p>Add its local address to check whether it responds.</p>
        <Button tone="secondary" icon={Plus} onClick={() => open({ kind: 'device', deviceType: 'Printer' })}>Add printer</Button>
      </article>}
    </div>
    <p className="network-footnote"><strong>{serverName}</strong> checks devices every minute. A device may block ping and still be available by TCP.</p>
  </>;
}
