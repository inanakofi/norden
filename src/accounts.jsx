import React, { useEffect, useState } from 'react';
import { Plus, Users } from '@phosphor-icons/react';
import { Button, CardHeader, Dialog, PageHeading } from './ui.jsx';
import { Field, PasswordField, PrivatePage, UsernameField } from './private-ui.jsx';
import { privateRequest } from './private-api.js';

export function AccountsPage({ auth }) {
  return <PrivatePage title="Account" description="Sign in to use your private records." auth={auth}>
    <AccountDetails auth={auth} />
  </PrivatePage>;
}

function AccountDetails({ auth }) {
  const [members, setMembers] = useState([]);
  const [error, setError] = useState('');
  const [dialog, setDialog] = useState(null);
  const [invitation, setInvitation] = useState(null);
  const [busy, setBusy] = useState(false);
  const { user, csrf } = auth.session;

  useEffect(() => {
    if (user.role !== 'owner') return;
    let active = true;
    privateRequest('members').then(({ members }) => {
      if (active) setMembers(members);
    }, (failure) => { if (active) setError(failure.message); });
    return () => { active = false; };
  }, [user.id, user.role]);

  async function update(action, payload) {
    try {
      const value = await privateRequest('account', csrf, action, payload);
      if (value.members) setMembers(value.members);
      if (value.invitation) setInvitation(value);
      if (action === 'logout' || action === 'password') await auth.refresh();
    } catch (failure) {
      if (failure.status === 401 && action !== 'password') await auth.refresh();
      throw failure;
    }
  }

  async function click(action, data) {
    setBusy(true);
    setError('');
    try { await update(action, data); } catch (failure) { setError(failure.message); }
    finally { setBusy(false); }
  }

  return <>
    <PageHeading title="Account" description={user.display_name}>
      <Button tone="secondary" onClick={() => click('logout')} disabled={busy}>Sign out</Button>
    </PageHeading>
    <section className="panel full-panel">
      <div className="private-row"><div><h2>Your sign-in</h2><p>@{user.username} · {user.role === 'owner' ? 'Owner' : 'Member'}</p></div>
        <Button tone="secondary" onClick={() => setDialog('password')}>Change password</Button></div>
      {error && <p role="alert" className="inline-error">{error}</p>}
    </section>
    {user.role === 'owner' && <section className="panel full-panel">
      <CardHeader title="Household accounts" icon={Users} />
      <div className="private-row"><p>Invite members to keep their own private records.</p>
        <Button icon={Plus} onClick={() => setDialog('invite')}>Invite member</Button></div>
      <ul className="private-list">{members.map((member) => <li className="private-row" key={member.id}>
        <div><strong>{member.display_name}</strong><small>@{member.username} · {member.role === 'owner' ? 'Owner'
          : member.disabled ? 'Disabled' : member.joined ? 'Member' : 'Invitation pending'}</small></div>
        {member.role !== 'owner' && <div className="private-actions">
          {!member.joined && !member.disabled && <Button tone="secondary" disabled={busy}
            onClick={() => click('reissue', { id: member.id })}>New invitation</Button>}
          <Button tone="secondary" disabled={busy} onClick={() => setDialog(member)}>{member.disabled ? 'Enable' : 'Disable'}</Button>
        </div>}
      </li>)}</ul>
    </section>}
    {dialog === 'password' && <Dialog title="Change password" onClose={() => setDialog(null)}
      onSubmit={(form) => update('password', Object.fromEntries(form))} submitLabel="Change password">
      <PasswordField name="current_password" label="Current password" />
      <PasswordField fresh label="New password" />
      <p>Changing your password signs this account out on other devices.</p>
    </Dialog>}
    {dialog === 'invite' && <Dialog title="Invite member" onClose={() => setDialog(null)}
      onSubmit={(form) => update('invite', Object.fromEntries(form))} submitLabel="Create invitation">
      <Field label="Display name" name="display_name" autoComplete="off" maxLength={70} /><UsernameField />
    </Dialog>}
    {dialog?.id && <Dialog title={(dialog.disabled ? 'Enable ' : 'Disable ') + dialog.display_name + '?'}
      onClose={() => setDialog(null)} submitLabel={dialog.disabled ? 'Enable' : 'Disable'} danger={!dialog.disabled}
      onSubmit={() => update(dialog.disabled ? 'enable' : 'disable', { id: dialog.id })}>
      <p>{dialog.disabled ? 'The member can sign in again.' : 'The member’s current sessions will end. Their records stay saved.'}</p>
    </Dialog>}
    {!dialog && invitation && <Dialog title="Member invitation" onClose={() => setInvitation(null)}>
      <p>Share this username and code privately. The code can be used once and expires after 24 hours.</p>
      <dl className="invitation-code"><dt>Username</dt><dd>{invitation.username}</dd>
        <dt>Invitation code</dt><dd><code>{invitation.invitation}</code></dd></dl>
    </Dialog>}
  </>;
}
