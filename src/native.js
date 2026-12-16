// Gives the page what claude.ai gives it on the web, using the iPhone instead.
import { LocalNotifications } from '@capacitor/local-notifications';
import { Preferences } from '@capacitor/preferences';
import { Filesystem, Directory, Encoding } from '@capacitor/filesystem';
import { Share } from '@capacitor/share';

const KEY = 'nixt.rows';
let rows = null, listener = null, chain = Promise.resolve();
const load = async () => {
  if (!rows) { const { value } = await Preferences.get({ key: KEY }); rows = value ? JSON.parse(value) : {}; }
  return rows;
};
const tell = () => listener?.({
  metadata: { fromCache: false },
  docs: Object.entries(rows).map(([id, v]) => ({ id, data: () => structuredClone(v) })),
});
const write = change => (chain = chain.catch(() => {}).then(async () => {
  const next = { ...(await load()) };
  change(next);
  await Preferences.set({ key: KEY, value: JSON.stringify(next) });
  rows = next;
  tell();
}));
const db = {
  doc: path => {
    const id = path.split('/').pop();
    return { set: v => write(r => { r[id] = JSON.parse(JSON.stringify(v)); }), delete: () => write(r => { delete r[id]; }) };
  },
  collection: () => ({ onSnapshot: (ok, bad) => { listener = ok; load().then(tell, bad); } }),
};
const downloads = {
  save: async ({ filename, data }) => {
    const { uri } = await Filesystem.writeFile({ path: filename, data: await data.text(), directory: Directory.Cache, encoding: Encoding.UTF8 });
    await Share.share({ title: filename, files: [uri] });
  },
};
const caps = { db, downloads, user: { id: async () => 'me' } };
window.claude = { use: async name => caps[name] ?? null };

let job = Promise.resolve();
const native = window.nixtNative = {
  on: false,
  enable: async () => {
    const { display } = await LocalNotifications.requestPermissions();
    const granted = display === 'granted';
    if (granted) {
      await Preferences.set({ key: 'nixt.reminders.paused', value: 'false' });
      native.on = true;
    }
    return native.on;
  },
  disable: async () => {
    // Set the persistent off switch first, then wait for any in-flight schedule
    // operation before cancelling. This prevents a late schedule from restoring alerts.
    native.on = false;
    await Preferences.set({ key: 'nixt.reminders.paused', value: 'true' });
    job = job.catch(() => {}).then(async () => {
      const { notifications } = await LocalNotifications.getPending();
      if (notifications.length) {
        await LocalNotifications.cancel({ notifications: notifications.map(({ id }) => ({ id })) });
      }
    });
    await job;
    return true;
  },
  // iOS keeps at most 64 waiting notifications, so the page sends the next 60.
  // All scheduling is serialized with cancellation; the saved off switch wins.
  schedule: list => (job = job.catch(() => {}).then(async () => {
    const { value } = await Preferences.get({ key: 'nixt.reminders.paused' });
    if (!native.on || value === 'true') return;
    const { notifications } = await LocalNotifications.getPending();
    if (notifications.length) await LocalNotifications.cancel({ notifications: notifications.map(({ id }) => ({ id })) });
    const { value: paused } = await Preferences.get({ key: 'nixt.reminders.paused' });
    if (!native.on || paused === 'true') return;
    if (list.length) await LocalNotifications.schedule({ notifications: list.map((n, i) => ({ id: i + 1, title: n.title, body: n.body, schedule: { at: n.at } })) });
  })),
};
const check = async () => {
  try {
    const permission = (await LocalNotifications.checkPermissions()).display === 'granted';
    const { value } = await Preferences.get({ key: 'nixt.reminders.paused' });
    native.on = permission && value !== 'true';
  } catch {}
  dispatchEvent(new Event('nixt-resume'));
};
addEventListener('load', check);
document.addEventListener('visibilitychange', () => { if (!document.hidden) check(); });
