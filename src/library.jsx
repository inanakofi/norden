import React, { useId, useState } from 'react';
import { ArrowRight, BookOpen, CookingPot, MagnifyingGlass } from '@phosphor-icons/react';
import { searchMatches, useCatalog } from './catalog.js';
import { Button, Empty, IconButton, PageHeading } from './ui.jsx';

export function RecipeLibrary({ data, open }) {
  const { catalog, error, retry } = useCatalog();
  const [collection, setCollection] = useState('Ghanaian');
  const [query, setQuery] = useState('');
  const [family, setFamily] = useState('');
  const [limit, setLimit] = useState(18);
  const searchId = useId();
  const familyId = useId();
  const saved = new Set(data.recipes.map((recipe) => recipe.catalog_key).filter(Boolean));
  const available = (catalog?.recipes || []).filter((item) => item.collection === collection);
  const families = [...new Set(available.map((item) => item.family))].sort((a, b) => a.localeCompare(b));
  const visible = available.filter((item) => (!family || item.family === family) &&
    searchMatches([item.name, item.family, item.origin, item.tags, ...item.ingredients.map(({ name }) => name)].join(' '), query));

  return <>
    <PageHeading title="Recipe catalog" description="Browse Ghanaian dishes and international favourites.">
      <a href="#meals" className="button button-secondary">My recipes</a>
    </PageHeading>
    {error && <section className="panel full-panel"><Empty icon={BookOpen} title={error}><Button onClick={retry}>Retry</Button></Empty></section>}
    {!error && !catalog && <div className="skeleton" role="status"><span className="visually-hidden">Loading the recipe catalog</span></div>}
    {catalog && <>
      <section className="panel full-panel catalog-filter-panel" aria-label="Filter the recipe catalog">
        <div className="filters" role="group" aria-label="Recipe collection">
          {['Ghanaian', 'International'].map((option) => <button key={option} type="button" aria-pressed={collection === option}
            onClick={() => { setCollection(option); setFamily(''); setQuery(''); setLimit(18); }}>{option}</button>)}
        </div>
        <search className="search-field">
          <label htmlFor={searchId}>Search recipes</label>
          <div><MagnifyingGlass size={19} aria-hidden="true" /><input id={searchId} name="query" type="search" value={query}
            placeholder={collection === 'Ghanaian' ? 'Try beef jollof or light soup' : 'Try chicken or pasta'}
            onChange={(event) => { setQuery(event.target.value); setLimit(18); }} /></div>
        </search>
        <div className="form-field catalog-family">
          <label htmlFor={familyId}>Dish family</label>
          <select id={familyId} value={family} onChange={(event) => { setFamily(event.target.value); setLimit(18); }}>
            <option value="">All dishes</option>
            {families.map((option) => <option key={option} value={option}>{option}</option>)}
          </select>
        </div>
      </section>
      <div className="section-heading">
        <h2>{family || `${collection} recipes`}</h2>
        <span role="status">{visible.length} {visible.length === 1 ? 'recipe' : 'recipes'}</span>
      </div>
      {visible.length ? <div className="devices-grid library-grid">
        {visible.slice(0, limit).map((item) => <article className="panel device-card library-card" key={item.key}>
          <header><span className={`card-icon recipe-${item.style}`}><CookingPot size={22} aria-hidden="true" /></span>
            <IconButton icon={ArrowRight} label={`View ${item.name}`} onClick={() => open({
              kind: 'catalog-recipe', item, sources: catalog.sources,
            })} /></header>
          <h2>{item.name}</h2>
          <p>{collection === 'Ghanaian' ? item.family : item.origin}</p>
          <div className="device-footer"><span>{item.minutes} min · Serves {item.servings}</span>{saved.has(item.key) && <strong>Saved</strong>}</div>
        </article>)}
      </div> : <div className="panel"><Empty icon={MagnifyingGlass} title="No recipes match.">
        Try a different word or choose another dish family.
      </Empty></div>}
      {visible.length > limit && <div className="load-more"><Button tone="secondary" onClick={() => setLimit(limit + 18)}>Show more recipes</Button></div>}
    </>}
  </>;
}
