import React, { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import {
  Archive, Basket, BookOpen, CalendarBlank, CalendarDots, CookingPot, DotsThree, Heartbeat, HouseLine, ListChecks, Moon, Notebook,
  Sun, UserCircle, Wallet, WifiHigh,
} from '@phosphor-icons/react';
import { dateKey, fromKey, longDate, shortDate } from './dates.js';
import { HouseholdDialog } from './forms.jsx';
import { Button, IconButton, Toast } from './ui.jsx';
import { Chores, Groceries, Meals, Network, Overview } from './views.jsx';
import { Calendar, Pantry, Reference, Shopping, Today } from './household.jsx';
import { RecipeLibrary } from './library.jsx';
import { privateRequest } from './private-api.js';

const Finance = lazy(() => import('./finance.jsx').then(({ Finance }) => ({ default: Finance })));
const Health = lazy(() => import('./health.jsx').then(({ Health }) => ({ default: Health })));
const Accounts = lazy(() => import('./accounts.jsx').then(({ AccountsPage }) => ({ default: AccountsPage })));

const pages = [
  { id: 'overview', title: 'Overview', icon: HouseLine, view: Overview },
  { id: 'today', title: 'Today', icon: CalendarBlank, view: Today },
  { id: 'groceries', title: 'Groceries', icon: Basket, view: Groceries },
  { id: 'meals', title: 'Meals', icon: CookingPot, view: Meals },
  { id: 'recipes', title: 'Recipes', icon: BookOpen, view: RecipeLibrary },
  { id: 'chores', title: 'Chores', icon: ListChecks, view: Chores },
  { id: 'pantry', title: 'Use it first', icon: Archive, view: Pantry },
  { id: 'calendar', title: 'Calendar', icon: CalendarDots, view: Calendar },
  { id: 'reference', title: 'Reference', icon: Notebook, view: Reference },
  { id: 'network', title: 'Network', icon: WifiHigh, view: Network },
  { id: 'finance', title: 'Finance', icon: Wallet, view: Finance, private: true },
  { id: 'health', title: 'Health', icon: Heartbeat, view: Health, private: true },
  { id: 'account', title: 'Account', icon: UserCircle, view: Accounts, private: true },
  { id: 'shopping', title: 'Shopping mode', icon: Basket, view: Shopping, subpage: true },
];
const mobileLimit = 4;

function currentPage() {
  return pages.find(({ id }) => id === location.hash.slice(1)) || pages[0];
}

function startingTheme() {
  try {
    const saved = localStorage.getItem('norden-theme');
    if (saved === 'dark' || saved === 'light') return saved;
  } catch { /* System preference still works when storage is unavailable. */ }
  return 'system';
}

async function request(path, options) {
  const response = await fetch(path, { cache: 'no-store', ...options });
  const isJson = response.headers.get('content-type')?.includes('application/json');
  const data = isJson ? await response.json() : null;
  if (!response.ok || !data) throw new Error(data?.error || 'Norden is unavailable. Try again in a moment.');
  return data;
}

class ViewErrorBoundary extends React.Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return <section className="panel full-panel">
      <h1>Couldn’t open this view</h1>
      <p>Reload Norden to get the latest version.</p>
      <Button onClick={() => window.location.reload()}>Reload Norden</Button>
    </section>;
  }
}

export function App() {
  const [page, setPage] = useState(currentPage);
  const [data, setData] = useState(null);
  const [connection, setConnection] = useState('loading');
  const [today, setToday] = useState(dateKey);
  const [modal, setModal] = useState(null);
  const [toast, setToast] = useState(null);
  const [checking, setChecking] = useState(false);
  const [theme, setTheme] = useState(startingTheme);
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches);
  const [narrowNavigation, setNarrowNavigation] = useState(() => matchMedia('(max-width: 767px)').matches);
  const [fallbackMenu, setFallbackMenu] = useState(false);
  const [session, setSession] = useState(null);
  const [sessionError, setSessionError] = useState('');
  const [reminders, setReminders] = useState([]);
  const [financeShortcut, setFinanceShortcut] = useState(null);
  const main = useRef(null);
  const extraNav = useRef(null);
  const moreButton = useRef(null);
  const latest = useRef(null);
  const inProgress = useRef(false);
  const sequence = useRef(0);
  const dialogSequence = useRef(0);
  const toastTimer = useRef(null);
  const sessionCheck = useRef(0);
  const dark = theme === 'dark' || (theme === 'system' && systemDark);
  const serverName = data?.server_name || 'Norden server';
  const supportsPopover = 'showPopover' in HTMLElement.prototype;

  useEffect(() => {
    const layout = matchMedia('(max-width: 767px)');
    const change = ({ matches }) => {
      setNarrowNavigation(matches);
      setFallbackMenu(false);
    };
    layout.addEventListener('change', change);
    return () => layout.removeEventListener('change', change);
  }, []);

  useEffect(() => {
    if (narrowNavigation && supportsPopover) extraNav.current.setAttribute('popover', 'auto');
    else extraNav.current.removeAttribute('popover');
  }, [narrowNavigation, supportsPopover]);

  const publish = useCallback((value) => {
    latest.current = value;
    setData(value);
    setConnection('online');
  }, []);

  const sync = useCallback(async () => {
    setToday(dateKey());
    if (inProgress.current) return;
    const operation = ++sequence.current;
    try {
      const value = await request('/api/state');
      if (operation === sequence.current) publish(value);
    } catch {
      if (operation === sequence.current) setConnection('offline');
    }
  }, [publish]);

  const refresh = useCallback(async () => {
    const check = ++sessionCheck.current;
    try {
      const next = await privateRequest('session');
      if (check === sessionCheck.current) {
        setSessionError('');
        setSession(next);
      }
    } catch (failure) {
      if (check !== sessionCheck.current) return;
      setSession(null);
      setSessionError(failure.message);
    }
  }, []);

  useEffect(() => {
    refresh();
    const check = () => { if (!document.hidden) refresh(); };
    const timer = window.setInterval(check, 15000);
    window.addEventListener('focus', check);
    document.addEventListener('visibilitychange', check);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', check);
      document.removeEventListener('visibilitychange', check);
    };
  }, [refresh]);

  const userId = session?.user?.id;
  const reminderCheck = useRef(0);
  const updateReminders = useCallback(async () => {
    const check = ++reminderCheck.current;
    if (!userId) return;
    try {
      const { items } = await privateRequest('reminders?day=' + today);
      if (check === reminderCheck.current) setReminders({ userId, items });
    } catch {
      if (check === reminderCheck.current) setReminders([]);
    }
  }, [userId, today]);

  useEffect(() => { updateReminders(); }, [updateReminders]);

  function logExpense(tripId) {
    setFinanceShortcut({ tripId, key: ++dialogSequence.current });
    location.hash = 'finance';
  }

  useEffect(() => {
    const onNavigation = () => {
      setModal(null);
      setPage(currentPage());
      if (extraNav.current?.hasAttribute('popover') && extraNav.current.matches(':popover-open')) extraNav.current.hidePopover();
      setFallbackMenu(false);
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    };
    window.addEventListener('hashchange', onNavigation);
    return () => window.removeEventListener('hashchange', onNavigation);
  }, []);

  useEffect(() => {
    sync();
    const whenVisible = () => { if (!document.hidden) sync(); };
    const timer = window.setInterval(whenVisible, 15000);
    document.addEventListener('visibilitychange', whenVisible);
    window.addEventListener('focus', whenVisible);
    return () => {
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', whenVisible);
      window.removeEventListener('focus', whenVisible);
    };
  }, [sync]);

  useEffect(() => {
    const scheme = matchMedia('(prefers-color-scheme: dark)');
    const update = (event) => setSystemDark(event.matches);
    scheme.addEventListener('change', update);
    return () => scheme.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    if (theme === 'system') delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = theme;
    try { localStorage.setItem('norden-theme', theme); } catch { /* theme stays selected for this visit */ }
  }, [theme]);

  useEffect(() => () => clearTimeout(toastTimer.current), []);

  function notify(message, kind = 'status') {
    if (!message) return;
    clearTimeout(toastTimer.current);
    setToast({ message, kind });
    toastTimer.current = setTimeout(() => setToast(null), 4100);
  }

  function open(model) {
    setModal({ ...model, key: ++dialogSequence.current });
  }

  async function submit(action, values, message) {
    if (inProgress.current) throw new Error('Another change is being saved. Try again in a moment.');
    inProgress.current = true;
    ++sequence.current;
    try {
      const response = await request('/api/actions', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Norden-Token': latest.current.csrf,
        },
        body: JSON.stringify({ action, data: values }),
      });
      publish(response.state);
      notify(typeof message === 'function' ? message(response.result) : message);
      return response.result;
    } finally {
      inProgress.current = false;
    }
  }

  async function act(action, values, message) {
    try {
      await submit(action, values, message);
      return true;
    } catch (error) {
      notify(error.message, 'error');
      sync();
      return false;
    }
  }

  async function refreshNetwork() {
    setChecking(true);
    try {
      await act('device.refresh', {}, 'Network status updated.');
    } finally {
      setChecking(false);
    }
  }

  const View = page.view;
  const auth = {
    session, error: sessionError, refresh, updateReminders, financeShortcut,
    consumeShortcut: () => setFinanceShortcut(null),
    reminders: userId && reminders.userId === userId ? reminders.items : [],
    logExpense,
  };
  const menuPages = pages.filter(({ id, subpage }) => !subpage && (id !== 'network' || data?.monitor_lan !== false));
  function pageLink({ id, title, icon: Icon }) {
    const active = id === page.id || (id === 'groceries' && page.id === 'shopping');
    return <a href={`#${id}`} key={id} className={id === 'finance' ? 'private-nav-start' : undefined} aria-current={active ? 'page' : undefined}>
      <Icon size={21} weight={active ? 'duotone' : 'regular'} aria-hidden="true" /><span>{title}</span>
    </a>;
  }

  return <div className="app-shell">
    <a className="skip-link" href="#main-content" onClick={(event) => { event.preventDefault(); main.current?.focus(); }}>Skip to content</a>
    <aside className="rail">
      <a className="brand" href="#overview">
        <span className="brand-icon"><HouseLine size={25} weight="duotone" aria-hidden="true" /></span>
        <span>Norden<small>Home dashboard</small></span>
      </a>
      <nav className="navigation" aria-label="Main navigation">
        {menuPages.slice(0, mobileLimit).map(pageLink)}
        <button ref={moreButton} type="button" className="nav-more" aria-controls="norden-extra-nav"
          data-active={menuPages.slice(mobileLimit).some(({ id }) => id === page.id) || undefined}
          {...(supportsPopover ? { popoverTarget: 'norden-extra-nav' } : {
            'aria-expanded': fallbackMenu, onClick: () => setFallbackMenu((open) => !open),
          })}><DotsThree size={21} weight="bold" aria-hidden="true" /><span>More</span></button>
        <div id="norden-extra-nav" ref={extraNav} className="nav-extra" data-fallback-open={fallbackMenu || undefined}
          onKeyDown={(event) => {
            if (!supportsPopover && fallbackMenu && event.key === 'Escape') {
              setFallbackMenu(false);
              moreButton.current?.focus();
            }
          }}>{menuPages.slice(mobileLimit).map(pageLink)}</div>
      </nav>
      <div className="rail-footer">
        <span className="rail-status-icon"><WifiHigh size={18} aria-hidden="true" /></span>
        <div><strong>{serverName}</strong><small>{connection === 'online' ? 'Server connected' : connection === 'loading' ? 'Connecting…' : 'Connection lost'}</small></div>
      </div>
    </aside>
    <div className="workspace">
      <header className="topbar">
        <span className="breadcrumb"><HouseLine size={17} aria-hidden="true" /><span>Home</span><span className="breadcrumb-divider">/</span><strong>{page.title}</strong></span>
        <span className="topbar-date"><CalendarBlank size={18} aria-hidden="true" />
          <time dateTime={today}>
            <span className="topbar-date-full">{longDate(fromKey(today))}</span>
            <span className="topbar-date-short">{shortDate(today)}</span>
          </time></span>
        <IconButton label={dark ? 'Use light theme' : 'Use dark theme'} icon={dark ? Sun : Moon}
          className="theme-toggle" onClick={() => setTheme(dark ? 'light' : 'dark')} />
      </header>
      <main id="main-content" ref={main} tabIndex={-1} className="main-content">
        {connection === 'offline' && <div className="connection-banner" role="status">
          <span>{data ? 'Connection lost. Showing the last loaded changes.' : 'Couldn’t connect to the home server.'}</span>
          <Button tone="secondary" onClick={sync}>Retry</Button>
        </div>}
        {data ? <ViewErrorBoundary key={page.id}><Suspense fallback={<div className="loading-layout" role="status">
          <span className="visually-hidden">Loading view…</span>
          <div className="skeleton skeleton-heading" /><div className="skeleton" />
        </div>}>
          <View key={page.id + (page.private ? String(userId || 'guest') : '')} data={data} today={today} open={open} act={act}
            refreshNetwork={refreshNetwork} checking={checking} serverName={serverName} auth={auth} submit={submit} />
        </Suspense></ViewErrorBoundary> :
          connection === 'loading' && <div className="loading-layout" role="status">
            <span className="visually-hidden">Loading Norden</span>
            <div className="skeleton skeleton-heading" /><div className="skeleton skeleton-hero" />
            <div className="dashboard-grid"><div className="skeleton" /><div className="skeleton" /></div>
          </div>}
      </main>
    </div>
    {modal && data && <HouseholdDialog key={modal.key} model={modal} data={data} today={today} open={open} close={() => setModal(null)}
      submit={submit} act={act} />}
    <Toast message={toast?.message} kind={toast?.kind} dismiss={() => setToast(null)} />
  </div>;
}
