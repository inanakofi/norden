import { useEffect, useState } from 'react';

let pendingCatalog;

function loadCatalog() {
  if (!pendingCatalog) {
    pendingCatalog = fetch('/recipe-catalog.json').then((response) => {
      if (!response.ok) throw new Error('Couldn’t load the recipe catalog.');
      return response.json();
    }).catch((error) => {
      pendingCatalog = undefined;
      throw error;
    });
  }
  return pendingCatalog;
}

export function useCatalog() {
  const [catalog, setCatalog] = useState(null);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    loadCatalog().then((value) => { if (active) setCatalog(value); },
      (failure) => { if (active) setError(failure.message); });
    return () => { active = false; };
  }, [attempt]);
  return { catalog, error, retry() { setError(''); setAttempt((value) => value + 1); } };
}

export function normalizeSearch(value) {
  return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replaceAll('ɛ', 'e').replaceAll('ɔ', 'o')
    .replace(/[^a-z0-9]+/g, ' ').trim();
}

export function searchMatches(value, query) {
  const normalized = normalizeSearch(value);
  return normalizeSearch(query).split(' ').every((term) => normalized.includes(term));
}

function ingredientKey(value) {
  const full = normalizeSearch(value);
  if (/\b(stock|sauce|powder|oil|paste|flour)\b/.test(full)) return full;
  const equivalents = [
    [/\b(eggs?)\b/, 'egg'], [/\b(tomatoes?|tomatoe)\b/, 'tomato'], [/\b(chicken|hen)\b/, 'chicken'],
    [/\b(beef|steak)\b/, 'beef'], [/\b(kontomire|nkontomire|cocoyam leaves)\b/, 'kontomire'],
    [/\b(okra|okro)\b/, 'okra'], [/\b(prawn|prawns|shrimp)\b/, 'prawn'],
    [/\b(spinach)\b/, 'spinach'], [/\b(plantain|plantains)\b/, 'plantain'],
    [/\b(mushroom|mushrooms)\b/, 'mushroom'], [/\b(onion|onions)\b/, 'onion'],
  ];
  return equivalents.find(([pattern]) => pattern.test(full))?.[1] || full;
}

export function matchingRecipes(name, recipes) {
  const wanted = ingredientKey(name);
  if (!wanted) return [];
  return recipes.filter((recipe) => recipe.ingredients.some((item) => ingredientKey(item.name) === wanted));
}
