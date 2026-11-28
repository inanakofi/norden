export async function privateRequest(path, csrf, action, data = {}) {
  const response = await fetch('/api/private/' + path, {
    cache: 'no-store',
    ...(action && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Norden-Token': csrf },
      body: JSON.stringify({ action, data }),
    }),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload) {
    const error = new Error(payload?.error || 'The server did not respond. Try refreshing Norden.');
    error.status = response.status;
    throw error;
  }
  return payload;
}
