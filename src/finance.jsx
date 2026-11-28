import React, { useEffect, useState } from 'react';
import { CalendarBlank, Plus } from '@phosphor-icons/react';
import { Button, Dialog, FormField, PageHeading } from './ui.jsx';
import { ConfirmRemove, Field, PrivatePage, PrivateTabs, RecordActions, usePrivateData } from './private-ui.jsx';
import { privateRequest } from './private-api.js';
import { fromKey, shortDate } from './dates.js';

const sections = ['Budget', 'Expenses', 'Bills', 'Subscriptions'];
const proposedCurrencies = ['GHS', 'USD', 'EUR', 'GBP', 'CAD', 'NGN', 'ZAR', 'AUD', 'INR', 'JPY', 'KES'];
const intervals = { 1: 'Monthly', 3: 'Every 3 months', 6: 'Every 6 months', 12: 'Yearly' };
const decimal = (cents) => cents == null ? '' : (cents / 100).toFixed(2);
const formatMonth = new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' });

export function Finance({ auth, today }) {
  return <PrivatePage title="Finance" description="A private view of your household spending." auth={auth}>
    <FinanceDetails auth={auth} today={today} />
  </PrivatePage>;
}

function FinanceDetails({ auth, today }) {
  const [month, setMonth] = useState(today.slice(0, 7));
  const [section, setSection] = useState('Budget');
  const [model, setModel] = useState(null);
  const [error, setError] = useState('');
  const [data, load, loadError] = usePrivateData('finance?month=' + month, auth.refresh);
  const { csrf } = auth.session;
  const reminderKey = auth.financeShortcut?.key;

  useEffect(() => {
    if (!reminderKey || !data?.currency) return;
    const trip = data.trips.find((entry) => entry.id === auth.financeShortcut.tripId);
    setSection('Expenses');
    setModel({ kind: 'expense', day: trip?.day || today, tripId: auth.financeShortcut.tripId });
  }, [reminderKey, auth.financeShortcut, data?.currency, today]);

  async function mutate(action, payload) {
    setError('');
    try {
      await privateRequest('finance', csrf, action, payload);
      await load();
      auth.updateReminders();
    } catch (failure) {
      if (failure.status === 401) await auth.refresh();
      throw failure;
    }
  }

  async function advance(entry) {
    try {
      await mutate('subscription.advance', { id: entry.id, expected_day: entry.day });
    } catch (failure) {
      setError(failure.message);
    }
  }

  if (!data) return <><PageHeading title="Finance" />
    {loadError ? <><p role="alert">{loadError}</p><Button onClick={load}>Retry</Button></> : <p role="status">Loading finance records…</p>}
  </>;
  const { currency, categories } = data;
  const money = (cents) => new Intl.NumberFormat(undefined, {
    style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).format(cents / 100);
  const edit = (kind, entry) => setModel({ kind, entry });
  const drop = (kind, entry, label = entry.name, extra = {}) => setModel({
    kind: 'delete', label, action: kind + '.delete', payload: kind === 'budget' ? { month, category: entry.category } : { id: entry.id }, ...extra,
  });
  const spent = data.expenses.reduce((total, expense) => total + expense.cents, 0);
  const budgeted = data.budgets.reduce((total, budget) => total + budget.cents, 0);
  const budgetCategories = new Set(data.budgets.map((budget) => budget.category));
  const spentAgainstBudget = data.expenses.reduce((total, expense) => total + (budgetCategories.has(expense.category) ? expense.cents : 0), 0);

  return <>
    <PageHeading title="Finance" description="Your budgets, purchases, bills and renewals.">
      {currency && <>
        <Button tone="secondary" onClick={() => edit('currency')}>Currency · {currency}</Button>
        <Button icon={Plus} onClick={() => setModel({ kind: 'expense', day: today })}>Add expense</Button>
      </>}
    </PageHeading>
    {(error || loadError) && <p role="alert" className="inline-error">{error || loadError}</p>}
    {!currency ? <section className="panel full-panel">
      <h2>Choose a currency</h2><p>Use one currency for your limits, expenses, bills and subscriptions.</p>
      <Button onClick={() => edit('currency')}>Set currency</Button>
    </section> : <>
      <div className="private-toolbar">
        <PrivateTabs label="Finance views" items={sections} current={section} onChange={setSection} />
        {['Budget', 'Expenses'].includes(section) && <Field label="Month" name="month" type="month" required={false}
          min="1900-01" max="2199-12" value={month} onChange={(event) => { if (event.target.value) setMonth(event.target.value); }} />}
      </div>
      {section === 'Budget' && <>
        <section className="private-summary" aria-label="Monthly budget summary">
          <div><span>Budgeted</span><strong>{money(budgeted)}</strong></div>
          <div><span>Spent this month</span><strong>{money(spent)}</strong></div>
          <div><span>Left in budgeted categories</span><strong>{money(budgeted - spentAgainstBudget)}</strong></div>
        </section>
        <section className="panel full-panel">
          <div className="private-row"><h2>{formatMonth.format(fromKey(month + '-01'))} limits</h2>
            <Button icon={Plus} tone="secondary" onClick={() => edit('budget')}>Set limit</Button></div>
          <ul className="private-list">{categories.map((category) => {
            const budget = data.budgets.find((item) => item.category === category);
            const actual = data.expenses.filter((item) => item.category === category).reduce((total, item) => total + item.cents, 0);
            return <li className="private-row" key={category}>
              <div><strong>{category}</strong><small>{money(actual)} spent {budget ? 'of ' + money(budget.cents) : '· No limit'}</small>
                {!!budget?.cents && <progress aria-label={category + ' budget used'} max={budget.cents} value={Math.min(actual, budget.cents)} />}
              </div>
              <div className="private-actions">
                {budget && <span>{money(Math.abs(budget.cents - actual))} {actual > budget.cents ? 'over' : 'left'}</span>}
                <RecordActions name={category + ' limit'} edit={() => edit('budget', budget || { category })}
                  remove={budget ? () => drop('budget', budget, category + ' limit') : undefined} />
              </div>
            </li>;
          })}</ul>
        </section>
      </>}
      {section === 'Expenses' && <section className="panel full-panel">
        <div className="private-row"><h2>Expense log</h2><strong>{money(spent)} total</strong></div>
        {!data.expenses.length && <p className="muted">No expenses in this month.</p>}
        <ul className="private-list">{data.expenses.map((entry) => <li key={entry.id} className="private-row">
          <div><strong>{entry.name}</strong><small>{shortDate(entry.day)} · {entry.category}{entry.trip_id ? ' · Shopping receipt' : ''}{entry.bill_id ? ' · Bill payment' : ''}</small>
            {entry.notes && <p>{entry.notes}</p>}</div>
          <div className="private-actions"><strong>{money(entry.cents)}</strong>
            {!entry.bill_id && <RecordActions name={entry.name} edit={() => edit('expense', entry)} remove={() => drop('expense', entry)} />}
          </div></li>)}</ul>
      </section>}
      {section === 'Bills' && <section className="panel full-panel">
        <div className="private-row"><h2>Bills</h2><Button icon={Plus} onClick={() => edit('bill')}>Add bill</Button></div>
        {!data.bills.length && <p className="muted">No bills yet.</p>}
        <ul className="private-list">{data.bills.map((entry) => <li key={entry.id} className="private-row">
          <div><strong>{entry.name}</strong><small>{entry.category} · Due {shortDate(entry.day)} · Expected {money(entry.expected_cents)}</small>
            <small>{entry.paid_day ? 'Paid ' + money(entry.paid_cents) + ' on ' + shortDate(entry.paid_day) : entry.day < today ? 'Overdue' : 'Unpaid'}</small></div>
          <div className="private-actions">
            <Button tone="secondary" onClick={() => edit('payment', entry)}>{entry.paid_day ? 'Edit payment' : 'Mark paid'}</Button>
            {entry.paid_day && <Button tone="secondary" onClick={() => setModel({
              kind: 'confirm', label: 'Undo payment?', action: 'bill.unpay', payload: { id: entry.id },
              detail: 'This marks the bill unpaid and removes the linked expense.',
            })}>Undo payment</Button>}
            <RecordActions name={entry.name} edit={() => edit('bill', entry)} remove={entry.paid_day ? undefined : () => drop('bill', entry)} />
          </div>
        </li>)}</ul>
      </section>}
      {section === 'Subscriptions' && <section className="panel full-panel">
        <div className="private-row"><h2>Subscriptions</h2><div className="private-actions">
          <a className="button button-secondary" href="/api/private/finance.ics" download><CalendarBlank size={18} aria-hidden="true" />Export reminders</a>
          <Button icon={Plus} onClick={() => edit('subscription')}>Add subscription</Button>
        </div></div>
        {data.subscriptions.some((item) => item.active) && <p className="muted">Monthly equivalent for active plans {money(
          Math.round(data.subscriptions.filter((item) => item.active).reduce((total, item) => total + item.cents / item.months, 0)),
        )}.</p>}
        {!data.subscriptions.length && <p className="muted">No subscriptions yet.</p>}
        <ul className="private-list">{data.subscriptions.map((entry) => <li key={entry.id}>
          <div className="private-row">
            <div><strong>{entry.name}</strong><small>{money(entry.cents)} · {intervals[entry.months]} · {money(Math.round(entry.cents / entry.months))}/month</small>
              <small>{entry.active ? 'Renews ' + shortDate(entry.day) + ' · Reminder ' +
                (entry.reminder_days ? entry.reminder_days + ' days before' : 'on the renewal day') : 'Inactive'}</small>
              {entry.notes && <p>{entry.notes}</p>}
            </div>
            <div className="private-actions">
              {!!entry.active && entry.day <= today && <Button tone="secondary" onClick={() => advance(entry)}>Advance renewal</Button>}
              <RecordActions name={entry.name} edit={() => edit('subscription', entry)} remove={() => drop('subscription', entry, entry.name, {
                detail: 'This also removes the saved price history for this subscription.',
              })} />
            </div>
          </div>
          <details className="private-details"><summary>Price history for {entry.name}</summary>
            <ul>{data.prices.filter((item) => item.subscription_id === entry.id).map((item) => (
              <li key={item.id}>{shortDate(item.day)} · {money(item.cents)} · {intervals[item.months]}</li>
            ))}</ul>
          </details>
        </li>)}</ul>
      </section>}
    </>}
    {model?.kind === 'delete' && <ConfirmRemove record={model} onClose={() => setModel(null)}
      onSubmit={() => mutate(model.action, model.payload)} />}
    {model?.kind === 'confirm' && <Dialog title={model.label} onClose={() => setModel(null)} submitLabel="Undo payment"
      onSubmit={() => mutate(model.action, model.payload)}><p>{model.detail}</p></Dialog>}
    {model && !['delete', 'confirm'].includes(model.kind) && <FinanceForm model={model} data={data} today={today} month={month}
      close={() => {
        if (model.kind === 'expense' && reminderKey) auth.consumeShortcut();
        setModel(null);
      }} save={mutate} />}
  </>;
}

function FinanceForm({ model, data, today, month, close, save }) {
  const { kind, entry = {} } = model;
  const title = {
    currency: 'Set currency', budget: 'Set monthly limit', expense: entry.id ? 'Edit expense' : model.tripId ? 'Log shopping receipt' : 'Add expense',
    bill: entry.id ? 'Edit bill' : 'Add bill', payment: entry.paid_day ? 'Edit payment' : 'Mark bill paid',
    subscription: entry.id ? 'Edit subscription' : 'Add subscription',
  }[kind];
  async function submit(form) {
    const payload = Object.fromEntries(form);
    if (entry.id) payload.id = entry.id;
    if (kind === 'budget') payload.month = month;
    if (kind === 'expense') payload.trip_id = payload.trip_id ? Number(payload.trip_id) : null;
    if (kind === 'subscription') payload.active = form.has('active');
    await save(kind === 'payment' ? 'bill.pay' : kind + '.save', payload);
  }
  const amount = (value, label = 'Amount') => <Field label={label} name="amount" type="number" min="0" max="999999999" step="0.01" value={decimal(value)} />;
  const selectedTrip = entry.trip_id || model.tripId;
  const archivedTrip = selectedTrip && !data.trips.some((trip) => trip.id === selectedTrip);
  return <Dialog title={title} onClose={close} onSubmit={submit}>
    {kind === 'currency' && <>
      <Field label="Currency code" name="currency" value={data.currency || ''} maxLength={3} minLength={3} list="finance-currencies"
        help="Use a three-letter code such as GHS. Pick a currency before you add records." />
      <datalist id="finance-currencies">{proposedCurrencies.map((code) => <option key={code} value={code} />)}</datalist>
    </>}
    {['expense', 'bill', 'subscription'].includes(kind) && <Field label={kind === 'expense' ? 'Description' : 'Name'} name="name"
      maxLength={100} value={entry.name || (model.tripId ? 'Groceries' : '')} />}
    {['budget', 'expense', 'bill'].includes(kind) && <Field label="Category" name="category" options={data.categories}
      value={entry.category || (model.tripId ? 'Groceries' : kind === 'bill' ? 'Utilities' : data.categories[0])} disabled={kind === 'budget' && !!entry.category} />}
    {kind === 'budget' && entry.category && <input name="category" type="hidden" value={entry.category} />}
    {kind === 'budget' && amount(entry.cents, 'Monthly limit')}
    {kind === 'expense' && <>
      <div className="form-columns">
        <Field label="Purchase date" name="day" type="date" value={entry.day || model.day || today} />
        {amount(entry.cents, 'Total paid')}
      </div>
      <TripField data={data} tripId={selectedTrip} currentExpenseId={entry.id} archived={archivedTrip} />
      <Field label="Notes" name="notes" type="textarea" value={entry.notes} required={false} />
    </>}
    {kind === 'bill' && <div className="form-columns">
      <Field label="Due date" name="day" type="date" value={entry.day || today} />
      {amount(entry.expected_cents, 'Expected amount')}
    </div>}
    {kind === 'payment' && <>
      <p>{entry.name}</p>
      <div className="form-columns">
        <Field label="Date paid" name="day" type="date" value={entry.paid_day || today} />
        {amount(entry.paid_cents ?? entry.expected_cents, 'Actual amount paid')}
      </div>
    </>}
    {kind === 'subscription' && <>
      <div className="form-columns">
        {amount(entry.cents, 'Price per renewal')}
        <FormField label="Billing interval">
          <select name="months" defaultValue={entry.months || 1}>
            {Object.entries(intervals).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
          </select>
        </FormField>
      </div>
      <div className="form-columns">
        <Field label="Next renewal" name="day" type="date" value={entry.day || today} />
        <Field label="Remind me days before" name="reminder_days" type="number" min="0" max="30" value={entry.reminder_days ?? 7} />
      </div>
      <Field label="Price effective date" name="price_day" type="date" value={today} />
      <label className="private-checkbox"><input type="checkbox" name="active" defaultChecked={entry.active !== 0} /> Active subscription</label>
      <Field label="Notes" name="notes" type="textarea" value={entry.notes} required={false} />
    </>}
  </Dialog>;
}

function TripField({ data, tripId, archived, currentExpenseId }) {
  return <FormField label="Shopping trip"><select name="trip_id" defaultValue={tripId || ''}>
    <option value="">No linked trip</option>
    {archived && <option value={tripId}>Previously linked trip</option>}
    {data.trips.filter((trip) => !trip.expense_id || trip.expense_id === currentExpenseId).map((trip) => <option value={trip.id} key={trip.id}>
      {shortDate(trip.day)} · {trip.item_count} {trip.item_count === 1 ? 'item' : 'items'} · Trip {trip.id}
    </option>)}
  </select></FormField>;
}
