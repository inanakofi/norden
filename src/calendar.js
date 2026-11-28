const { PlainDate } = globalThis.Temporal ?? (await import('temporal-polyfill')).Temporal;

export function plusDays(key, count) {
  return PlainDate.from(key).add({ days: count }).toString();
}

export function daysBetween(start, end) {
  return PlainDate.from(end).since(PlainDate.from(start)).days;
}

export function weekKeys(key) {
  const day = PlainDate.from(key);
  const first = day.subtract({ days: day.dayOfWeek - 1 });
  return Array.from({ length: 7 }, (_, index) => first.add({ days: index }).toString());
}

export function eventsOn(events, key) {
  return events.filter((event) => {
    if (event.day === key) return true;
    if (event.day > key || event.repeat === 'none') return false;
    const start = PlainDate.from(event.day);
    const day = PlainDate.from(key);
    if (event.repeat === 'weekly') return day.since(start).days % 7 === 0;
    if (event.repeat === 'monthly') return day.day === start.day;
    return day.month === start.month && day.day === start.day;
  }).sort((first, second) => first.start_time.localeCompare(second.start_time) || first.name.localeCompare(second.name));
}

export const effectiveDue = (chore) => chore.snoozed_until || chore.due;

export function choresOn(chores, key) {
  return chores.filter((chore) => {
    const due = effectiveDue(chore);
    if (chore.finished || key < due) return false;
    if (key === due) return true;
    return chore.repeat_days > 0 && PlainDate.from(key).since(PlainDate.from(chore.due)).days % chore.repeat_days === 0;
  });
}
