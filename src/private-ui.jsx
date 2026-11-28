import React, { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Eye, EyeSlash, LockKey, PencilSimple, Trash, WarningCircle } from '@phosphor-icons/react';
import { Button, Dialog, FormField, IconButton, PageHeading, SelectOptions } from './ui.jsx';
import { privateRequest } from './private-api.js';

export function Field({ label, name, value = '', options, required = true, help, type = 'text', ...props }) {
  return <FormField label={label} help={help}>{options
    ? <select name={name} required={required} defaultValue={value} {...props}><SelectOptions values={options} /></select>
    : type === 'textarea'
      ? <textarea name={name} required={required} defaultValue={value} maxLength={1000} {...props} />
      : <input name={name} required={required} defaultValue={value} type={type} {...props} />}
  </FormField>;
}

export function PrivateTabs({ items, current, onChange, label }) {
  return <div className="private-tabs filters" role="group" aria-label={label}>
    {items.map((item) => <button key={item} type="button" aria-pressed={item === current} onClick={() => onChange(item)}>{item}</button>)}
  </div>;
}

export function RecordActions({ name, edit, remove }) {
  return <div className="private-actions">
    {edit && <IconButton icon={PencilSimple} label={'Edit ' + name} onClick={edit} />}
    {remove && <IconButton icon={Trash} label={'Delete ' + name} onClick={remove} />}
  </div>;
}

export function ConfirmRemove({ record, onClose, onSubmit }) {
  return <Dialog title={'Delete ' + record.label + '?'} danger onClose={onClose} onSubmit={onSubmit} submitLabel="Delete">
    <p>{record.detail || 'This removes the record from your account.'}</p>
  </Dialog>;
}

export function usePrivateData(path, refreshSession) {
  const [state, setState] = useState(null);
  const [error, setError] = useState('');
  const sequence = useRef(0);
  const load = useCallback(async () => {
    const request = ++sequence.current;
    setError('');
    try {
      const result = await privateRequest(path);
      if (request === sequence.current) setState({ path, result });
    } catch (failure) {
      if (request !== sequence.current) return;
      if (failure.status === 401) await refreshSession();
      if (request === sequence.current) setError(failure.message);
    }
  }, [path, refreshSession]);

  useEffect(() => {
    load();
    return () => { sequence.current++; };
  }, [load]);
  return [state?.path === path ? state.result : null, load, error];
}

export function PrivatePage({ title, description, auth, children }) {
  if (auth.session?.user) return children;
  return <>
    <PageHeading title={title} description={description} />
    <section className="panel full-panel auth-panel">
      <span className="card-icon"><LockKey size={22} aria-hidden="true" /></span>
      {auth.error ? <><p role="alert">{auth.error}</p><Button onClick={auth.refresh}>Retry</Button></>
        : !auth.session ? <p role="status">Loading account access…</p>
          : <AccountAccess key={String(auth.session.needs_setup)} auth={auth} />}
    </section>
  </>;
}

export function PasswordField({ name = 'password', fresh = false, label = 'Password' }) {
  const id = useId();
  const [visible, setVisible] = useState(false);
  return <div className="form-field">
    <label htmlFor={id}>{label} <span aria-hidden="true" className="required-mark">*</span></label>
    <div className="password-field">
      <input id={id} name={name} type={visible ? 'text' : 'password'} autoComplete={fresh ? 'new-password' : 'current-password'}
        required minLength={fresh ? 15 : undefined} maxLength={128} enterKeyHint="done" spellCheck={false}
        aria-describedby={fresh ? id + '-hint' : undefined} />
      <IconButton icon={visible ? EyeSlash : Eye} label={visible ? 'Hide password' : 'Show password'}
        className="password-toggle" onClick={() => setVisible(!visible)} aria-controls={id} />
    </div>
    {fresh && <small id={id + '-hint'}>Use at least 15 characters.</small>}
  </div>;
}

export function UsernameField({ value = '' }) {
  return <Field label="Username" name="username" value={value} autoComplete="username" spellCheck={false}
    autoCapitalize="none" autoCorrect="off" minLength={3} maxLength={40} />;
}

function AccountAccess({ auth }) {
  const [mode, setMode] = useState(auth.session.needs_setup ? 'setup' : 'login');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const title = { setup: 'Create owner account', accept: 'Accept invitation', login: 'Sign in' }[mode];
  async function submit(event) {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(event.currentTarget));
    setMessage('');
    setBusy(true);
    try {
      await privateRequest('account', auth.session.csrf, mode, data);
      await auth.refresh();
    } catch (failure) {
      setMessage(failure.message);
    } finally {
      setBusy(false);
    }
  }
  return <>
    <h2>{title}</h2>
    {mode === 'setup' && <p>Generate a one-time setup code on the server. Use it here to claim this installation.</p>}
    {mode === 'accept' && <p>Enter the username and one-time invitation code from your Norden owner.</p>}
    {!auth.session.secure && <div className="auth-notice">
      <WarningCircle size={20} aria-hidden="true" />
      <p>This connection uses unencrypted HTTP. Use a trusted network, or open Norden over HTTPS.</p>
    </div>}
    <form key={mode} className="private-form" method="post" onSubmit={submit}>
      <UsernameField />
      {mode === 'setup' && <Field label="Display name" name="display_name" autoComplete="name" maxLength={70} />}
      {mode !== 'login' && <Field label={mode === 'setup' ? 'Setup code' : 'Invitation code'} name="code" maxLength={43}
        autoComplete="off" autoCapitalize="none" spellCheck={false} />}
      <PasswordField fresh={mode !== 'login'} />
      {message && <p className="inline-error" role="alert">{message}</p>}
      <div className="private-actions"><Button type="submit" disabled={busy}>{busy ? 'Working…' : title}</Button>
        {mode !== 'setup' && <Button disabled={busy} tone="secondary" onClick={() => {
          setMessage(''); setMode(mode === 'login' ? 'accept' : 'login');
        }}>{mode === 'login' ? 'I have an invitation' : 'Back to sign in'}</Button>}</div>
    </form>
    {mode === 'login' && <details><summary>Forgot your password?</summary>
      <p>Ask the person who manages the server to reset your password from its terminal.</p></details>}
  </>;
}
