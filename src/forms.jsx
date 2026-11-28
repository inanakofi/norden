import React, { useRef, useState } from 'react';
import {
  Archive, ArrowRight, Basket, BookOpen, CalendarBlank, CookingPot, ListChecks, PencilSimple, Plus,
  Trash, WifiHigh,
} from '@phosphor-icons/react';
import { shortDate } from './dates.js';
import { AISLES, Button, CATEGORIES, DEVICE_TYPES, Dialog, FormField, IconButton, SelectOptions, SLOTS } from './ui.jsx';
import { RecipeMark } from './views.jsx';
import { ExtraDialog } from './household-forms.jsx';

function withId(item, values) {
  return item ? { ...values, id: item.id } : values;
}

function IngredientFields({ seed }) {
  const rows = seed.length ? seed : [{ name: '', quantity: '', aisle: 'Produce' }];
  const counter = useRef(rows.length);
  const [items, setItems] = useState(() => rows.map((row, index) => ({ ...row, key: index })));
  return <fieldset className="ingredients-fields">
    <legend>Ingredients</legend>
    {items.map((item, index) => <div className="ingredient-row" key={item.key}>
      <FormField label="Ingredient"><input name="ingredient_name" defaultValue={item.name} maxLength={90} required /></FormField>
      <FormField label="Quantity"><input name="ingredient_quantity" defaultValue={item.quantity} maxLength={40} /></FormField>
      <FormField label="Aisle"><select name="ingredient_aisle" defaultValue={item.aisle}><SelectOptions values={AISLES} /></select></FormField>
      <IconButton icon={Trash} label={`Remove ingredient ${index + 1}`} disabled={items.length === 1}
        onClick={() => setItems(items.filter(({ key }) => key !== item.key))} />
    </div>)}
    <Button tone="secondary" icon={Plus} disabled={items.length >= 40}
      onClick={() => setItems([...items, { key: counter.current++, name: '', quantity: '', aisle: 'Produce' }])}>Add ingredient</Button>
  </fieldset>;
}

function DeviceFields({ item, initialType, lan }) {
  const [mode, changeMode] = useState(item ? (item.port ? 'tcp' : 'ping') : initialType === 'Printer' ? 'tcp' : 'ping');
  return <>
    <FormField label="Device name"><input name="name" autoFocus required maxLength={90} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Device type"><select name="kind" defaultValue={item?.kind || initialType || 'Other'}>
        <SelectOptions values={DEVICE_TYPES} />
      </select></FormField>
      <FormField label="IPv4 address" help={`Use an address on ${lan}.`}>
        <input name="address" required maxLength={15} defaultValue={item?.address} inputMode="decimal" spellCheck="false" />
      </FormField>
    </div>
    <div className="form-columns">
      <FormField label="Check method"><select name="mode" value={mode} onChange={(event) => changeMode(event.target.value)}>
        <option value="ping">Ping</option><option value="tcp">TCP port</option>
      </select></FormField>
      {mode === 'tcp' && <FormField label="TCP port">
        <input name="port" type="number" required min="1" max="65535" defaultValue={item?.port || (initialType === 'Printer' ? 9100 : '')} />
      </FormField>}
    </div>
  </>;
}

export function HouseholdDialog({ model, data, today, open, close, submit, act }) {
  const { kind, item } = model;
  if (kind === 'quick') {
    const choices = [
      ['grocery', 'Grocery item', Basket],
      ['meal', 'Plan a meal', CalendarBlank],
      ['recipe', 'Save a recipe', CookingPot],
      ['chore', 'Chore', ListChecks],
      ['event', 'Household event', CalendarBlank],
      ['pantry', 'Food to use first', Archive],
      ['reference', 'Home reference', BookOpen],
      ...(data.monitor_lan === false ? [] : [['device', 'Network device', WifiHigh]]),
    ];
    return <Dialog title="Quick add" icon={Plus} onClose={close}>
      <div className="quick-choices">
        {choices.map(([key, text, Icon], index) => <button className="quick-choice" key={key} type="button" autoFocus={index === 0}
          onClick={() => open({ kind: key, day: today })}>
          <span className="card-icon"><Icon size={19} aria-hidden="true" /></span>{text}<ArrowRight size={18} aria-hidden="true" />
        </button>)}
      </div>
    </Dialog>;
  }
  if (kind === 'confirm') return <Dialog title={model.title} icon={Trash} onClose={close} danger submitLabel={model.label || 'Remove'}
    onSubmit={() => submit(model.action, model.data, model.message)}><p className="confirm-copy">{model.text}</p></Dialog>;

  if (kind === 'grocery') return <Dialog title={item ? 'Edit grocery item' : 'Add grocery item'} icon={Basket} onClose={close}
    submitLabel={item ? 'Save changes' : 'Add item'}
    onSubmit={(fields) => submit('grocery.save', withId(item, Object.fromEntries(fields)), item ? 'Item updated.' : 'Item added.')}>
    <FormField label="Item"><input name="name" autoFocus required maxLength={90} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Quantity"><input name="quantity" maxLength={40} defaultValue={item?.quantity} placeholder="e.g. 1 carton" /></FormField>
      <FormField label="Aisle"><select name="aisle" defaultValue={item?.aisle || 'Produce'}><SelectOptions values={AISLES} /></select></FormField>
    </div>
  </Dialog>;

  if (kind === 'recipe') return <Dialog title={item ? 'Edit recipe' : 'Save a recipe'} icon={CookingPot} onClose={close}
    submitLabel="Save recipe" onSubmit={(fields) => {
      const quantities = fields.getAll('ingredient_quantity');
      const aisles = fields.getAll('ingredient_aisle');
      return submit('recipe.save', withId(item, {
        name: fields.get('name'), minutes: Number(fields.get('minutes')), servings: Number(fields.get('servings')),
        instructions: fields.get('instructions'), prep: fields.get('prep'), style: item?.style || ['leaf', 'sun', 'clay'][data.recipes.length % 3],
        ingredients: fields.getAll('ingredient_name').map((name, index) => ({ name, quantity: quantities[index], aisle: aisles[index] })),
      }), 'Recipe saved.');
    }}>
    <FormField label="Recipe name"><input name="name" autoFocus required maxLength={90} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Minutes"><input name="minutes" type="number" required min="1" max="1440" defaultValue={item?.minutes || 30} /></FormField>
      <FormField label="Servings"><input name="servings" type="number" required min="1" max="100" defaultValue={item?.servings || 2} /></FormField>
    </div>
    <IngredientFields seed={item?.ingredients || []} />
    <FormField label="Prep ahead"><textarea name="prep" rows="2" maxLength={500} defaultValue={item?.prep} /></FormField>
    <FormField label="Method"><textarea name="instructions" rows="4" maxLength={8000} defaultValue={item?.instructions} /></FormField>
  </Dialog>;

  if (kind === 'recipe-detail' || kind === 'meal-detail') {
    const isMeal = kind === 'meal-detail';
    const recipe = isMeal ? model.recipe : item;
    return <Dialog title={recipe.name} icon={CookingPot} onClose={close}>
      <div className="recipe-detail-intro">
        <RecipeMark recipe={recipe} size={29} />
        <div><strong>{recipe.minutes} min · Serves {recipe.servings}</strong>
          {isMeal && <p>{item.slot}, {shortDate(item.day)}</p>}</div>
        <IconButton icon={PencilSimple} label={isMeal ? 'Edit planned meal' : 'Edit recipe'} onClick={() => open(isMeal
          ? { kind: 'meal', item, day: item.day, recipe_id: recipe.id, slot: item.slot } : { kind: 'recipe', item: recipe })} />
      </div>
      {recipe.prep && <div className="recipe-detail-section"><h2>Prep ahead</h2><p>{recipe.prep}</p></div>}
      <div className="recipe-detail-section"><h2>Ingredients</h2>
        <ul>{recipe.ingredients.map(({ name, quantity }, index) => <li key={index}><span>{name}</span><span>{quantity}</span></li>)}</ul>
      </div>
      {recipe.instructions && <div className="recipe-detail-section"><h2>Method</h2><p>{recipe.instructions}</p></div>}
      <footer className="dialog-actions recipe-detail-actions">
        <IconButton icon={Trash} label={isMeal ? 'Remove planned meal' : 'Delete recipe'} onClick={() => open({
          kind: 'confirm', title: isMeal ? 'Remove this meal?' : `Delete ${recipe.name}?`,
          text: isMeal ? 'The recipe stays in your library.' : 'This deletes the recipe and removes it from the meal plan.',
          action: isMeal ? 'meal.delete' : 'recipe.delete', data: { id: item.id },
          message: isMeal ? 'Meal removed.' : 'Recipe deleted.',
        })} />
        {!isMeal && <Button tone="secondary" icon={CalendarBlank} onClick={() => open({ kind: 'meal', day: today, recipe_id: recipe.id })}>Plan meal</Button>}
        <Button icon={Basket} onClick={async () => {
          const saved = await act('recipe.shop', { id: recipe.id }, ({ added }) =>
            added ? `${added} ${added === 1 ? 'ingredient' : 'ingredients'} added to the grocery list.` : 'These ingredients are already on the list.');
          if (saved) close();
        }}>Add ingredients</Button>
      </footer>
    </Dialog>;
  }

  if (kind === 'meal') {
    if (!data.recipes.length) return <Dialog title="Plan a meal" icon={CalendarBlank} onClose={close}>
      <p className="confirm-copy">Save a recipe first so you can add it to your plan.</p>
      <Button icon={Plus} onClick={() => open({ kind: 'recipe' })}>Save a recipe</Button>
    </Dialog>;
    const defaultDay = model.day || today;
    const firstOpenSlot = SLOTS.find((slot) => !data.meals.some((meal) => meal.day === defaultDay && meal.slot === slot));
    return <Dialog title={item ? 'Reschedule meal' : 'Plan a meal'} icon={CalendarBlank} onClose={close} submitLabel="Save meal"
      onSubmit={(fields) => submit('meal.save', withId(item, {
        ...Object.fromEntries(fields), recipe_id: Number(fields.get('recipe_id')),
      }), item ? 'Meal updated.' : 'Meal planned.')}>
      <FormField label="Recipe"><select name="recipe_id" autoFocus required defaultValue={model.recipe_id || data.recipes[0].id}>
        {data.recipes.map((recipe) => <option key={recipe.id} value={recipe.id}>{recipe.name}</option>)}
      </select></FormField>
      <div className="form-columns">
        <FormField label="Date"><input name="day" type="date" required defaultValue={defaultDay} /></FormField>
        <FormField label="Meal"><select name="slot" defaultValue={model.slot || firstOpenSlot || 'Dinner'}><SelectOptions values={SLOTS} /></select></FormField>
      </div>
      <FormField label="Prep date" help="Leave blank to do the prep on the meal day.">
        <input name="prep_day" type="date" defaultValue={item?.prep_day || ''} />
      </FormField>
    </Dialog>;
  }

  if (kind === 'chore') return <Dialog title={item ? 'Edit chore' : 'Add a chore'} icon={ListChecks} onClose={close}
    submitLabel={item ? 'Save changes' : 'Add chore'} onSubmit={(fields) => submit('chore.save', withId(item, {
      ...Object.fromEntries(fields), repeat_days: Number(fields.get('repeat_days')),
    }), 'Chore saved.')}>
    <FormField label="Chore name"><input name="name" autoFocus required maxLength={90} defaultValue={item?.name} /></FormField>
    <div className="form-columns">
      <FormField label="Category"><select name="category" defaultValue={item?.category || 'Home'}><SelectOptions values={CATEGORIES} /></select></FormField>
      <FormField label="Due date"><input name="due" type="date" required defaultValue={item?.due || today} /></FormField>
    </div>
    <FormField label="Repeat every (days)" help="Enter 0 for a one-time chore.">
      <input name="repeat_days" type="number" required min="0" max="3650" defaultValue={item?.repeat_days ?? 0} />
    </FormField>
    <FormField label="Assigned to"><input name="assignee" maxLength={70} defaultValue={item?.assignee} /></FormField>
    <FormField label="Notes"><textarea name="notes" rows="3" maxLength={1000} defaultValue={item?.notes} /></FormField>
    {item && <Button tone="quiet" icon={Trash} onClick={() => open({
      kind: 'confirm', title: `Archive ${item.name}?`, text: 'This clears the reminder and keeps its completion history.',
      action: 'chore.archive', data: { id: item.id }, message: 'Chore archived.', label: 'Archive',
    })}>Archive chore</Button>}
  </Dialog>;

  if (kind === 'device') return <Dialog title={item ? 'Edit network device' : 'Add a network device'} icon={WifiHigh}
    onClose={close} submitLabel={item ? 'Save changes' : 'Add device'}
    onSubmit={(fields) => submit('device.save', withId(item, {
      ...Object.fromEntries(fields), port: Number(fields.get('port')),
    }), 'Device saved.')}>
    <DeviceFields item={item} initialType={model.deviceType} lan={data.lan} />
    {item && <Button tone="quiet" icon={Trash} onClick={() => open({
      kind: 'confirm', title: `Remove ${item.name}?`, text: 'Norden will stop checking this device.',
      action: 'device.delete', data: { id: item.id }, message: 'Device removed.',
    })}>Remove device</Button>}
  </Dialog>;

  return <ExtraDialog model={model} data={data} today={today} open={open} close={close} submit={submit} />;
}
