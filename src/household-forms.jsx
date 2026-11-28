import React, { useEffect, useRef, useState } from 'react';
import { Archive, Basket, BookOpen, CalendarBlank, Clock, CookingPot, Trash } from '@phosphor-icons/react';
import { effectiveDue, plusDays } from './calendar.js';
import { Button, Dialog, FormField, SelectOptions } from './ui.jsx';

const EVENT_TYPES = ['Appointment', 'Bin day', 'Delivery', 'Renewal', 'Other'];
const PANTRY_TYPES = ['Leftover', 'Opened', 'Freezer'];
const REFERENCE_TYPES = ['Bins & recycling', 'Appliances', 'Filters & parts', 'Maintenance', 'Other'];

function payload(fields, item, extra = {}) {
  return { ...Object.fromEntries(fields), ...extra, ...(item ? { id: item.id } : {}) };
}

function DeleteButton({ item, open, action, caption, text }) {
  return item && <Button tone="quiet" icon={Trash} onClick={() => open({
    kind: 'confirm', title: `Remove ${item.name}?`, text,
    action, data: { id: item.id }, message: 'Entry removed.',
  })}>{caption}</Button>;
}

function CatalogDetail({ item, sources, data, today, open, close, submit }) {
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const active = useRef(true);
  const saved = data.recipes.find((recipe) => recipe.catalog_key === item.key);

  useEffect(() => {
    active.current = true;
    return () => { active.current = false; };
  }, []);

  async function apply(action) {
    setError('');
    setWorking(true);
    try {
      if (action === 'shop') {
        await submit('catalog.shop', { key: item.key }, ({ added }) =>
          added ? `${added} ${added === 1 ? 'ingredient' : 'ingredients'} added to groceries.` : 'These ingredients are already on the list.');
        if (active.current) close();
      } else {
        const result = saved ? { recipe_id: saved.id } : await submit('catalog.save', { key: item.key }, 'Recipe saved.');
        if (active.current && action === 'plan') open({ kind: 'meal', day: today, recipe_id: result.recipe_id });
        else if (active.current) close();
      }
    } catch (failure) {
      if (active.current) setError(failure.message);
    } finally {
      if (active.current) setWorking(false);
    }
  }

  return <Dialog title={item.name} icon={CookingPot} onClose={close}>
    <div className="recipe-detail-intro"><div><strong>{item.minutes} min · Serves {item.servings}</strong>
      <p>{item.collection === 'Ghanaian' ? `Ghana · ${item.family}` : item.origin}</p></div></div>
    <div className="recipe-detail-section"><h2>Ingredients</h2>
      <ul>{item.ingredients.map(({ name, quantity }, index) => <li key={index}><span>{name}</span><span>{quantity}</span></li>)}</ul>
    </div>
    {item.prep && <div className="recipe-detail-section"><h2>Prep ahead</h2><p>{item.prep}</p></div>}
    <div className="recipe-detail-section"><h2>Method</h2><p>{item.instructions}</p></div>
    {item.sources.length > 0 && <div className="recipe-detail-section"><h2>Recipe references</h2>
      <ul>{item.sources.map((key) => sources[key] && <li key={key}>
        <a className="quiet-link" href={sources[key].url} target="_blank" rel="noreferrer">{sources[key].title}</a>
      </li>)}</ul>
    </div>}
    {error && <p className="inline-error" role="alert">{error}</p>}
    <footer className="dialog-actions">
      {!saved && <Button tone="secondary" disabled={working} onClick={() => apply('save')}>Save recipe</Button>}
      <Button tone="secondary" icon={CalendarBlank} disabled={working} onClick={() => apply('plan')}>Plan meal</Button>
      <Button icon={Basket} disabled={working} onClick={() => apply('shop')}>Add ingredients</Button>
    </footer>
  </Dialog>;
}

export function ExtraDialog({ model, data, today, open, close, submit }) {
  const { kind, item } = model;
  if (kind === 'catalog-recipe') return <CatalogDetail item={item} sources={model.sources} data={data}
    today={today} open={open} close={close} submit={submit} />;

  if (kind === 'snooze') {
    const tomorrow = plusDays(today, 1);
    const earliest = plusDays(effectiveDue(item), 1);
    const min = tomorrow > earliest ? tomorrow : earliest;
    return <Dialog title={`Snooze ${item.name}`} icon={Clock} onClose={close} submitLabel="Save new date"
      onSubmit={(fields) => submit('chore.snooze', { id: item.id, due: item.due, until: fields.get('until') }, 'Chore rescheduled.')}>
      <FormField label="Remind us on" help="The regular repeat schedule stays the same.">
        <input name="until" type="date" autoFocus required min={min} defaultValue={min} />
      </FormField>
    </Dialog>;
  }

  if (kind === 'event') return <Dialog title={item ? 'Edit household event' : 'Add household event'} icon={CalendarBlank}
    onClose={close} submitLabel={item ? 'Save changes' : 'Add event'}
    onSubmit={(fields) => submit('event.save', payload(fields, item, { reminder: Number(fields.get('reminder')) }), 'Event saved.')}>
    <FormField label="Event name"><input name="name" required autoFocus maxLength={100} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Category"><select name="kind" defaultValue={item?.kind || 'Appointment'}><SelectOptions values={EVENT_TYPES} /></select></FormField>
      <FormField label="Date"><input name="day" type="date" min="2000-01-01" max="2100-12-31" required defaultValue={item?.day || model.day || today} /></FormField>
    </div>
    <div className="form-columns">
      <FormField label="Start time" help="Leave blank for an all-day event."><input name="start_time" type="time" defaultValue={item?.start_time || ''} /></FormField>
      <FormField label="Repeats" help={item?.repeat && item.repeat !== 'none' ? 'Edits apply to the whole series.' : undefined}>
        <select name="repeat" defaultValue={item?.repeat || 'none'}>
          <option value="none">One time</option><option value="weekly">Weekly</option>
          <option value="monthly">Monthly</option><option value="yearly">Yearly</option>
        </select>
      </FormField>
    </div>
    <FormField label="Calendar reminder" help="Included when you export to your personal calendar.">
      <select name="reminder" defaultValue={item?.reminder || 0}>
        <option value="0">None</option><option value="30">30 minutes before</option><option value="1440">1 day before</option>
      </select>
    </FormField>
    <FormField label="Notes"><textarea name="notes" rows="3" maxLength={1500} defaultValue={item?.notes} /></FormField>
    <DeleteButton item={item} open={open} action="event.delete" caption="Remove event"
      text="This removes the event and any future occurrences from the household calendar." />
  </Dialog>;

  if (kind === 'pantry') return <Dialog title={item ? 'Edit food' : 'Add food to use first'} icon={Archive}
    onClose={close} submitLabel={item ? 'Save changes' : 'Add food'}
    onSubmit={(fields) => submit('pantry.save', payload(fields, item), 'Food saved.')}>
    <FormField label="Food"><input name="name" required autoFocus maxLength={90} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Quantity"><input name="quantity" maxLength={40} defaultValue={item?.quantity} /></FormField>
      <FormField label="Storage"><select name="kind" defaultValue={item?.kind || 'Leftover'}><SelectOptions values={PANTRY_TYPES} /></select></FormField>
    </div>
    <FormField label="Use-by date"><input name="use_by" type="date" min="2000-01-01" max="2100-12-31" defaultValue={item?.use_by || ''} /></FormField>
    <FormField label="Notes"><textarea name="notes" rows="3" maxLength={500} defaultValue={item?.notes} /></FormField>
  </Dialog>;

  if (kind === 'reference') return <Dialog title={item ? 'Edit home reference' : 'Add home reference'} icon={BookOpen}
    onClose={close} submitLabel={item ? 'Save changes' : 'Add reference'}
    onSubmit={(fields) => submit('reference.save', payload(fields, item), 'Reference saved.')}>
    <FormField label="Title"><input name="name" required autoFocus maxLength={100} defaultValue={item?.name} /></FormField>
    <FormField label="Category"><select name="kind" defaultValue={item?.kind || 'Other'}><SelectOptions values={REFERENCE_TYPES} /></select></FormField>
    <FormField label="Details"><textarea name="notes" required rows="5" maxLength={4000} defaultValue={item?.notes} /></FormField>
    <DeleteButton item={item} open={open} action="reference.delete" caption="Remove reference"
      text="This deletes the note from the shared home reference." />
  </Dialog>;
  return null;
}
