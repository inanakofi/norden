import React, { useId, useState } from 'react';
import {
  Archive, ArrowRight, ArrowUUpLeft, Basket, BookOpen, CalendarBlank, CaretLeft, CaretRight,
  Check, Clock, CookingPot, DownloadSimple, ListChecks, MagnifyingGlass, PencilSimple, Plus, Timer,
} from '@phosphor-icons/react';
import { choresOn, effectiveDue, eventsOn, plusDays, weekKeys } from './calendar.js';
import { fromKey, dueLabel, longDate, shortDate, weekDay } from './dates.js';
import { matchingRecipes, searchMatches, useCatalog } from './catalog.js';
import { AISLES, Button, CardHeader, Checks, Empty, IconButton, PageHeading } from './ui.jsx';

function EventRow({ event, open, occurrence }) {
  return <li><span className="card-icon"><CalendarBlank size={19} aria-hidden="true" /></span>
    <div className="detail-primary"><h3>{event.name}</h3>
      <p>{event.start_time || 'All day'} · {event.kind}{event.repeat !== 'none' ? ` · ${event.repeat}` : ''}</p>
      {event.notes && <p className="preserve-lines">{event.notes}</p>}
    </div>
    <IconButton icon={PencilSimple} label={`Edit ${event.name}`} onClick={() => open({ kind: 'event', item: event, day: occurrence })} />
  </li>;
}

export function ChoreActions({ chore, open, act, today }) {
  return <div className="item-actions">
    <Button tone="secondary" icon={Check} onClick={() => act('chore.complete',
      { id: chore.id, due: chore.due, day: today }, 'Chore completed.')}>Done</Button>
    <IconButton icon={Clock} label={`Snooze ${chore.name}`} onClick={() => open({ kind: 'snooze', item: chore })} />
    {chore.repeat_days > 0 && <IconButton icon={ArrowRight} label={`Skip one occurrence of ${chore.name}`}
      onClick={() => open({ kind: 'confirm', title: `Skip ${chore.name}?`, text: 'The next occurrence keeps its regular date.',
        action: 'chore.skip', data: { id: chore.id, due: chore.due, day: today }, message: 'Occurrence skipped.', label: 'Skip' })} />}
  </div>;
}

function ChoreRow({ chore, today, open, act }) {
  return <li>
    <span className="card-icon"><ListChecks size={19} aria-hidden="true" /></span>
    <div className="detail-primary"><h3>{chore.name}</h3>
      <p>{dueLabel(effectiveDue(chore), today)}{chore.assignee ? ` · ${chore.assignee}` : ''}</p>
    </div>
    <ChoreActions chore={chore} today={today} open={open} act={act} />
  </li>;
}

function MealRow({ meal, recipe, open, act, prep = false }) {
  if (!recipe) return null;
  return <li>
    <span className="card-icon">{prep ? <Timer size={19} aria-hidden="true" /> : <CookingPot size={19} aria-hidden="true" />}</span>
    <div className="detail-primary"><h3>{recipe.name}</h3><p>{meal.slot}{prep || meal.prep_day ? ` · ${shortDate(meal.day)}` : ''}</p>
      {prep && <p>{recipe.prep || 'Review the ingredients and get them ready.'}</p>}
    </div>
    <div className="item-actions">
      {prep && <Button tone="secondary" icon={meal.prepped ? ArrowUUpLeft : Check} onClick={() => act('meal.prep',
        { id: meal.id, prepped: !meal.prepped }, meal.prepped ? 'Prep reopened.' : 'Prep marked ready.')}>
        {meal.prepped ? 'Undo prep' : 'Ready'}</Button>}
      <IconButton icon={CalendarBlank} label={`Reschedule ${recipe.name}`} onClick={() => open({
        kind: 'meal', item: meal, day: meal.day, slot: meal.slot, recipe_id: recipe.id,
      })} />
    </div>
  </li>;
}

export function Today({ data, today, open, act, auth }) {
  const meals = data.meals.filter((meal) => meal.day === today);
  const prep = data.meals.filter((meal) => (meal.prep_day || meal.day) <= today && meal.day >= today &&
    (!meal.prepped || meal.day === today || meal.prep_day === today));
  const chores = data.chores.filter((chore) => !chore.finished && effectiveDue(chore) <= today);
  const events = eventsOn(data.events, today);
  const nextDate = plusDays(today, 1);
  const dinner = meals.find((meal) => meal.slot === 'Dinner');
  const recipeLookup = new Map(data.recipes.map((recipe) => [recipe.id, recipe]));
  const dinnerRecipe = dinner && recipeLookup.get(dinner.recipe_id);
  return <>
    <PageHeading title="Today" description={longDate(fromKey(today))}>
      <Button icon={Plus} onClick={() => open({ kind: 'quick' })}>Quick add</Button>
      {auth.session?.user && <Button tone="secondary" onClick={() => auth.logExpense()}>Add expense</Button>}
    </PageHeading>
    <div className="today-overview">
      <article className="panel today-lead">
        <span className="card-icon"><CalendarBlank size={23} aria-hidden="true" /></span>
        <h2>{dinnerRecipe ? dinnerRecipe.name : 'Dinner is open'}</h2>
        <p>{dinnerRecipe ? `Tonight’s dinner · ${dinnerRecipe.minutes} min` : 'Choose what’s for dinner.'}</p>
        {dinnerRecipe
          ? <Button tone="secondary" icon={CookingPot} onClick={() => open({ kind: 'meal-detail', item: dinner, recipe: dinnerRecipe })}>View dinner</Button>
          : <Button icon={Plus} onClick={() => open({ kind: 'meal', day: today, slot: 'Dinner' })}>Plan dinner</Button>}
      </article>
      <article className="panel agenda-panel">
        <CardHeader icon={Timer} title="Meal prep" />
        {prep.length ? <ul className="detail-list">{prep.map((meal) => <MealRow key={meal.id} meal={meal}
          recipe={recipeLookup.get(meal.recipe_id)} open={open} act={act} prep />)}</ul>
          : <Empty title="No prep scheduled."><a className="quiet-link" href="#meals">Open the meal plan</a></Empty>}
      </article>
      <article className="panel agenda-panel">
        <CardHeader icon={ListChecks} title="Chores due" route="chores" />
        {chores.length ? <ul className="detail-list">{chores.map((chore) => <ChoreRow key={chore.id}
          today={today} chore={chore} open={open} act={act} />)}</ul> : <Empty title="No chores due today." />}
      </article>
      <article className="panel agenda-panel">
        <CardHeader icon={CalendarBlank} title="Household events" route="calendar" />
        {events.length ? <ul className="detail-list">{events.map((event) => <EventRow key={event.id}
          open={open} event={event} occurrence={today} />)}</ul> : <Empty title="No events today." />}
        <p className="calendar-note">{eventsOn(data.events, nextDate).length ? `${eventsOn(data.events, nextDate).length} on tomorrow’s calendar.` : ''}</p>
      </article>
    </div>
    {auth.reminders.length > 0 && <article className="panel full-panel">
      <CardHeader icon={CalendarBlank} title="Your finance reminders" route="finance" />
      <ul className="private-list">{auth.reminders.map((item, index) => <li className="private-row" key={index}>
        <div><strong>{item.name}</strong><small>{item.detail}</small></div><span>{shortDate(item.day)}</span>
      </li>)}</ul>
    </article>}
  </>;
}

export function Calendar({ data, today, open, act }) {
  const [selected, select] = useState(today);
  const week = weekKeys(selected);
  const recipes = new Map(data.recipes.map((recipe) => [recipe.id, recipe]));
  function agenda(day) {
    return { events: eventsOn(data.events, day), meals: data.meals.filter((meal) => meal.day === day), chores: choresOn(data.chores, day) };
  }
  const day = agenda(selected);
  return <>
    <PageHeading title="Household calendar" description="Events, meals and chores on one schedule.">
      <a className="button button-secondary" href="/api/calendar.ics" download>
        <DownloadSimple size={18} aria-hidden="true" /> Export events
      </a>
      <Button icon={Plus} onClick={() => open({ kind: 'event', day: selected })}>Add event</Button>
    </PageHeading>
    <section className="panel full-panel" aria-label="Calendar week">
      <div className="panel-toolbar">
        <div><h2>{shortDate(week[0])} to {shortDate(week[6])}</h2><p>Weekly view</p></div>
        <div className="week-controls">
          <Button tone="quiet" onClick={() => select(today)}>Today</Button>
          <IconButton icon={CaretLeft} label="Previous calendar week" onClick={() => select(plusDays(selected, -7))} />
          <IconButton icon={CaretRight} label="Next calendar week" onClick={() => select(plusDays(selected, 7))} />
          <label className="calendar-jump"><span className="visually-hidden">Jump to date</span>
            <input aria-label="Jump to date" type="date" value={selected} min="2000-01-01" max="2100-12-31"
              onChange={(event) => { if (event.target.value) select(event.target.value); }} />
          </label>
        </div>
      </div>
      <div className="calendar-days">
        {week.map((key) => {
          const entry = agenda(key);
          const total = entry.events.length + entry.meals.length + entry.chores.length;
          return <button key={key} type="button" aria-pressed={key === selected} aria-current={key === today ? 'date' : undefined}
            className="calendar-day" onClick={() => select(key)}
            aria-label={`${longDate(fromKey(key))}, ${total} ${total === 1 ? 'entry' : 'entries'}`}>
            <span>{weekDay(fromKey(key))}</span><strong>{fromKey(key).getDate()}</strong>
            {total > 0 && <small>{total} <span>planned</span></small>}
          </button>;
        })}
      </div>
    </section>
    <div className="section-heading"><h2>{longDate(fromKey(selected))}</h2></div>
    <section className="panel full-panel" aria-label="Selected day agenda">
      {day.events.length || day.meals.length || day.chores.length ? <ul className="detail-list">
        {day.events.map((event) => <EventRow key={`event-${event.id}`} event={event} open={open} occurrence={selected} />)}
        {day.meals.map((meal) => <MealRow key={`meal-${meal.id}`} meal={meal}
          recipe={recipes.get(meal.recipe_id)} open={open} act={act} />)}
        {day.chores.map((chore) => <li key={`chore-${chore.id}`}><span className="card-icon"><ListChecks size={19} aria-hidden="true" /></span>
          <div className="detail-primary"><h3>{chore.name}</h3><p>{chore.assignee || 'Chore'}</p></div>
          {effectiveDue(chore) === selected && selected <= today ? <ChoreActions chore={chore} open={open} act={act} today={today} />
            : <small>{effectiveDue(chore) === selected ? 'Scheduled' : 'Recurring'}</small>}
        </li>)}
      </ul> : <Empty icon={CalendarBlank} title="Nothing scheduled." action="Add event" onAction={() => open({ kind: 'event', day: selected })} />}
    </section>
    <p className="network-footnote">Export sends your household events and chosen reminders to a calendar app.</p>
  </>;
}

export function Shopping({ data, act, open, submit, today, auth }) {
  const [last, setLast] = useState(null);
  const [working, setWorking] = useState(false);
  const [tripId, setTripId] = useState(null);
  const [error, setError] = useState('');
  const items = data.groceries.filter((item) => !item.done);
  const aisles = AISLES.filter((aisle) => items.some((item) => item.aisle === aisle));
  const undoItem = last && data.groceries.some((item) => item.id === last.id && item.done) ? last : null;
  const checked = data.groceries.some((item) => item.done);

  async function check(item, done) {
    setWorking(true);
    try {
      if (await act('grocery.toggle', { id: item.id, done })) setLast(done ? item : null);
    } finally {
      setWorking(false);
    }
  }

  async function finishTrip() {
    setWorking(true);
    setError('');
    try {
      const result = await submit('grocery.clear', { day: today }, 'Shopping trip saved.');
      setTripId(result?.trip_id || null);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setWorking(false);
    }
  }

  return <>
    <PageHeading title="Shopping mode" description={`${items.length} ${items.length === 1 ? 'item' : 'items'} left to buy`}>
      <a className="button button-secondary" href="#groceries">Full list</a>
      <Button icon={Plus} onClick={() => open({ kind: 'grocery' })}>Add item</Button>
    </PageHeading>
    <section className="panel full-panel shop-panel" aria-label="Unchecked groceries">
      <div className="shopping-feedback">
        <p role="status">{undoItem ? `${undoItem.name} checked off.` : 'Tap an item to check it off.'}</p>
        {undoItem && <Button tone="secondary" icon={ArrowUUpLeft} disabled={working} onClick={() => check(undoItem, false)}>Undo</Button>}
      </div>
      {aisles.length ? <div className="grocery-groups">
        {aisles.map((aisle) => <section className="grocery-group" key={aisle}><h2>{aisle}</h2>
          {items.filter((item) => item.aisle === aisle).map((item) => <Checks key={item.id} item={item}
            disabled={working} onChange={(done) => check(item, done)} />)}
        </section>)}
      </div> : <Empty icon={Check} title="All items checked off." />}
      {checked && <div className="shopping-finish"><Button tone="quiet" disabled={working} onClick={finishTrip}>Finish trip</Button></div>}
      {error && <p className="inline-error" role="alert">{error}</p>}
      {tripId && <div className="private-row pantry-match"><p>Trip saved to shopping history.</p>
        {auth.session?.user ? <Button tone="secondary" onClick={() => auth.logExpense(tripId)}>Log receipt total</Button>
          : <a className="text-link" href="#finance" onClick={() => auth.logExpense(tripId)}>Sign in to log receipt</a>}</div>}
    </section>
    {data.suggestions.length > 0 && <section aria-labelledby="suggestions-heading">
      <div className="section-heading"><h2 id="suggestions-heading">Frequently bought</h2></div>
      <div className="suggestion-list">{data.suggestions.map((item) => <Button key={item.name} tone="secondary" icon={Plus}
        onClick={() => act('grocery.save', { name: item.name, quantity: item.quantity, aisle: item.aisle }, 'Item added.')}>{item.name}</Button>)}</div>
    </section>}
  </>;
}

export function Pantry({ data, today, open }) {
  const { catalog } = useCatalog();
  const savedKeys = new Set(data.recipes.map((recipe) => recipe.catalog_key));
  const available = [...data.recipes, ...(catalog?.recipes || []).filter((recipe) => !savedKeys.has(recipe.key))];
  const items = [...data.pantry].sort((first, second) => (first.use_by || '9999').localeCompare(second.use_by || '9999'));
  const soon = plusDays(today, 3);
  return <>
    <PageHeading title="Use it first" description="Keep leftovers, opened ingredients and freezer items in view.">
      <Button icon={Plus} onClick={() => open({ kind: 'pantry' })}>Add food</Button>
    </PageHeading>
    {items.length ? <div className="devices-grid">
      {items.map((item) => {
        const matches = matchingRecipes(item.name, available).slice(0, 3);
        return <article className="panel device-card pantry-card" key={item.id}>
          <header><span className="card-icon"><Archive size={20} aria-hidden="true" /></span>
            <IconButton icon={PencilSimple} label={`Edit ${item.name}`} onClick={() => open({ kind: 'pantry', item })} /></header>
          <h2>{item.name}</h2><p>{item.kind}{item.quantity ? ` · ${item.quantity}` : ''}</p>
          {item.use_by && <p className={item.use_by <= soon ? 'due-now' : ''}>
            {item.use_by < today ? 'Past use-by date' : item.use_by === today ? 'Use today' : `Use by ${shortDate(item.use_by)}`}
          </p>}
          {item.notes && <p className="preserve-lines">{item.notes}</p>}
          {matches.length > 0 && (!item.use_by || item.use_by >= today) && <div className="recipe-suggestions">
            <h3>Recipes that use it</h3>
            {matches.map((recipe) => <button type="button" key={recipe.id || recipe.key} className="subtle-action"
              onClick={() => open(recipe.id ? { kind: 'recipe-detail', item: recipe } : { kind: 'catalog-recipe', item: recipe, sources: catalog.sources })}>
              {recipe.name}<ArrowRight size={14} aria-hidden="true" />
            </button>)}
          </div>}
          <Button tone="secondary" icon={Check} onClick={() => open({ kind: 'confirm', title: `Remove ${item.name}?`,
            text: 'This removes the food from your use-it-first list.', action: 'pantry.delete', data: { id: item.id },
            message: 'Food removed from the list.', label: 'Remove' })}>{item.use_by && item.use_by < today ? 'Remove food' : 'Used up'}</Button>
        </article>;
      })}
    </div> : <section className="panel"><Empty icon={Archive} title="Nothing to use up." action="Add food"
      onAction={() => open({ kind: 'pantry' })}>Start with a leftover or an opened ingredient.</Empty></section>}
  </>;
}

export function Reference({ data, open }) {
  const [query, change] = useState('');
  const id = useId();
  const entries = data.reference.filter((entry) => searchMatches(`${entry.name} ${entry.kind} ${entry.notes}`, query));
  return <>
    <PageHeading title="Home reference" description="Keep bin schedules, model numbers, filter sizes and maintenance notes handy.">
      <Button icon={Plus} onClick={() => open({ kind: 'reference' })}>Add reference</Button>
    </PageHeading>
    <search className="search-field"><label htmlFor={id}>Search references</label>
      <div><MagnifyingGlass size={19} aria-hidden="true" /><input id={id} name="query" type="search" value={query}
        placeholder="Try filters or recycling" onChange={(event) => change(event.target.value)} /></div>
    </search>
    {entries.length ? <div className="devices-grid reference-grid">
      {entries.map((entry) => <article className="panel device-card reference-card" key={entry.id}>
        <header><span className="card-icon"><BookOpen size={20} aria-hidden="true" /></span>
          <IconButton icon={PencilSimple} label={`Edit ${entry.name}`} onClick={() => open({ kind: 'reference', item: entry })} /></header>
        <h2>{entry.name}</h2><p>{entry.kind}</p><p className="reference-notes preserve-lines">{entry.notes}</p>
      </article>)}
    </div> : <div className="panel"><Empty icon={BookOpen} title={query ? 'No matching references.' : 'No reference notes yet.'}>
      {query ? 'Try a different word.' : 'Add a note someone at home might look for.'}
    </Empty></div>}
  </>;
}
