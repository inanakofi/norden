const calendar = new Intl.DateTimeFormat('en', { weekday: 'long', month: 'long', day: 'numeric' });
const short = new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric' });
const weekday = new Intl.DateTimeFormat('en', { weekday: 'short' });
const timestamp = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' });
const clock = new Intl.DateTimeFormat('en', { hour: 'numeric', minute: '2-digit' });

export function dateKey(value = new Date()) {
  return [value.getFullYear(), String(value.getMonth() + 1).padStart(2, '0'),
    String(value.getDate()).padStart(2, '0')].join('-');
}

export function fromKey(key) {
  const [year, month, day] = key.split('-').map(Number);
  return new Date(year, month - 1, day, 12);
}

export function addDays(value, days) {
  const result = new Date(value);
  result.setDate(result.getDate() + days);
  return result;
}

export function weekDays(offset = 0, today = dateKey()) {
  const base = fromKey(today);
  const monday = addDays(base, -((base.getDay() + 6) % 7) + offset * 7);
  return Array.from({ length: 7 }, (_, day) => addDays(monday, day));
}

export const longDate = (value) => calendar.format(value);
export const shortDate = (key) => short.format(fromKey(key));
export const weekDay = (value) => weekday.format(value);
export const timeStamp = (value) => timestamp.format(new Date(value));
export const shortTime = (value) => clock.format(new Date(value));

export function dueLabel(due, today) {
  if (due === today) return 'Due today';
  if (due < today) return `Overdue · ${shortDate(due)}`;
  if (due === dateKey(addDays(fromKey(today), 1))) return 'Tomorrow';
  return shortDate(due);
}
