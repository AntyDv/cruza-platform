// Browser QA and web clients keep only the encrypted offline queue across reloads.
// The non-extractable key belongs to this origin. It cannot protect against live XSS.
interface Envelope {
  iv: Uint8Array<ArrayBuffer>;
  ciphertext: ArrayBuffer;
}

const storeName = 'offline';
let database: Promise<IDBDatabase> | undefined;

function openStore() {
  database ??= new Promise<IDBDatabase>((resolve, reject) => {
    const req = indexedDB.open('cruza-field-v1', 1);
    req.onupgradeneeded = () => req.result.createObjectStore(storeName);
    req.onerror = () => reject(req.error);
    req.onsuccess = () => resolve(req.result);
  });
  return database;
}

async function read<T>(key: string) {
  const db = await openStore();
  return new Promise<T | undefined>((resolve, reject) => {
    const request = db.transaction(storeName).objectStore(storeName).get(key);
    request.onsuccess = () => resolve(request.result as T | undefined);
    request.onerror = () => reject(request.error);
  });
}

async function persist(record: Envelope, key: CryptoKey) {
  const db = await openStore();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(storeName, 'readwrite');
    tx.oncomplete = () => resolve();
    tx.onabort = () => reject(tx.error || new Error('No se guardaron los pendientes.'));
    const store = tx.objectStore(storeName);
    store.put(key, 'key');
    store.put(record, 'queue');
  });
}

export async function saveWebQueue(legacyKey: string, plaintext: string) {
  const key =
    (await read<CryptoKey>('key')) ??
    (await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const ciphertext = await crypto.subtle.encrypt(
    { name: 'AES-GCM', iv },
    key,
    new TextEncoder().encode(plaintext),
  );
  await persist({ iv, ciphertext }, key);
  if (localStorage.getItem(legacyKey) !== null) localStorage.removeItem(legacyKey);
}

export async function loadWebQueue(legacyKey: string) {
  const record = await read<Envelope>('queue');
  if (!record) return localStorage.getItem(legacyKey);
  const key = await read<CryptoKey>('key');
  if (!key) throw new Error('No se puede abrir la cola local. Conserva los datos de este navegador.');
  const plain = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: record.iv }, key, record.ciphertext);
  return new TextDecoder().decode(plain);
}
