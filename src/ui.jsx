import React, { useEffect, useId, useRef, useState } from 'react';
import { ArrowRight, ArrowUpRight, Check, Plus, X } from '@phosphor-icons/react';

export const AISLES = ['Produce', 'Dairy & eggs', 'Bakery', 'Pantry', 'Meat & fish', 'Frozen', 'Household', 'Other'];
export const CATEGORIES = ['Home', 'Plants', 'Maintenance', 'Subscriptions', 'Other'];
export const SLOTS = ['Breakfast', 'Lunch', 'Dinner'];
export const DEVICE_TYPES = ['Router', 'Printer', 'Service', 'Other'];

export function IconButton({ icon: Icon, label, className = '', ...props }) {
  return <button type="button" className={`icon-button ${className}`} aria-label={label} title={label} {...props}>
    <Icon size={18} aria-hidden="true" />
  </button>;
}

export function Button({ children, icon: Icon, tone = 'primary', type = 'button', ...props }) {
  return <button type={type} className={`button button-${tone}`} {...props}>
    {Icon && <Icon size={18} aria-hidden="true" />}{children}
  </button>;
}

export function PageHeading({ title, description, children }) {
  return <header className="page-heading">
    <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
    {children && <div className="heading-actions">{children}</div>}
  </header>;
}

export function CardHeader({ icon: Icon, title, route, children }) {
  return <header className="card-header">
    <span className="card-icon"><Icon size={20} aria-hidden="true" /></span>
    <h2>{title}</h2>
    {children}
    {route && <a className="icon-button card-link" href={`#${route}`} aria-label={`Open ${title}`} title={`Open ${title}`}>
      <ArrowUpRight size={19} aria-hidden="true" />
    </a>}
  </header>;
}

export function TextLink({ route, children }) {
  return <a className="text-link" href={`#${route}`}>{children}<ArrowRight size={15} aria-hidden="true" /></a>;
}

export function Empty({ icon: Icon, title, children, action, onAction }) {
  return <div className="empty">
    {Icon && <span className="empty-icon"><Icon size={25} aria-hidden="true" /></span>}
    <p className="empty-title">{title}</p>
    {children && <p>{children}</p>}
    {action && <Button tone="secondary" icon={Plus} onClick={onAction}>{action}</Button>}
  </div>;
}

export function Checks({ item, onChange, disabled = false }) {
  const id = useId();
  return <label className={`grocery-check ${item.done ? 'is-done' : ''}`} htmlFor={id}>
    <input id={id} type="checkbox" checked={Boolean(item.done)} disabled={disabled} onChange={(event) => onChange(event.target.checked)} />
    <span className="grocery-name">{item.name}</span>
    {item.quantity && <span className="grocery-quantity">{item.quantity}</span>}
  </label>;
}

export function OnlineStatus({ status, compact = false }) {
  const text = { online: 'Reachable', unreachable: 'No response', unavailable: 'Check unavailable', pending: 'Waiting' }[status];
  return <span className={`online-status status-${status}${compact ? ' compact' : ''}`}>
    <span className="status-dot" aria-hidden="true" />{text}
  </span>;
}

export function FormField({ label, help, children }) {
  const fieldId = useId();
  const id = children.props.id || fieldId;
  const description = [children.props['aria-describedby'], help && `${id}-help`].filter(Boolean).join(' ');
  const control = React.cloneElement(children, { id, 'aria-describedby': description || undefined });
  return <div className="form-field">
    <label htmlFor={id}>{label}{children.props.required && <span aria-hidden="true" className="required-mark"> *</span>}</label>
    {control}
    {help && <small id={`${id}-help`}>{help}</small>}
  </div>;
}

export function SelectOptions({ values }) {
  return values.map((value) => <option key={value} value={value}>{value}</option>);
}

export function Dialog({ title, icon: Icon, children, actions, onClose, onSubmit, submitLabel = 'Save', danger = false }) {
  const ref = useRef(null);
  const errorRef = useRef(null);
  const titleId = useId();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => {
      if (dialog.open) dialog.close();
    };
  }, []);

  useEffect(() => {
    if (error) errorRef.current?.focus();
  }, [error]);

  async function submit(event) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    setError('');
    setPending(true);
    try {
      await onSubmit(fields);
      onClose();
    } catch (failure) {
      setError(failure.message);
    } finally {
      setPending(false);
    }
  }

  return <dialog ref={ref} className="dialog" aria-labelledby={titleId} autoFocus={!onSubmit || undefined}
    onCancel={(event) => { event.preventDefault(); if (!pending) onClose(); }}>
    <header className="dialog-header">
      {Icon && <span className="card-icon"><Icon size={21} aria-hidden="true" /></span>}
      <h2 id={titleId}>{title}</h2>
      <IconButton icon={X} label="Close dialog" onClick={onClose} disabled={pending} />
    </header>
    {onSubmit ? <form className="dialog-form" aria-labelledby={titleId} action="/api/actions" method="post" onSubmit={submit}
      onInput={() => { if (error) setError(''); }}>
      <div className="dialog-body">
        {children}
        {error && <p className="inline-error" ref={errorRef} role="alert" tabIndex={-1}>{error}</p>}
      </div>
      <footer className="dialog-actions">
        <Button tone="secondary" autoFocus={danger} disabled={pending} onClick={onClose}>Cancel</Button>
        <Button type="submit" tone={danger ? 'danger' : 'primary'} disabled={pending}>{pending ? 'Saving…' : submitLabel}</Button>
      </footer>
    </form> : <>
      <div className="dialog-body">{children}</div>
      {actions && <footer className="dialog-actions">{actions}</footer>}
    </>}
  </dialog>;
}

export function Toast({ message, kind, dismiss }) {
  return <div className="toast-wrapper" role="status" aria-live="polite">
    {message && <div className={`toast ${kind === 'error' ? 'toast-error' : ''}`}>
      {kind !== 'error' && <Check size={19} aria-hidden="true" />}
      <span>{message}</span><IconButton icon={X} label="Dismiss message" onClick={dismiss} />
    </div>}
  </div>;
}
