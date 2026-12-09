// Webhook WhatsApp Business Platform (Cloud API) → tabella wa_messaggi.
// Da usare solo se il numero del club viene collegato alla Cloud API (vedi docs/whatsapp.md).
//
// Variabili da impostare (supabase secrets set ...):
//   WA_VERIFY_TOKEN   stringa scelta da noi, la stessa da inserire nella configurazione webhook di Meta
//   WA_APP_SECRET     "App secret" dell'app Meta, per verificare la firma X-Hub-Signature-256
// SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY sono già disponibili nelle Edge Functions.
//
// Salva solo quello che serve all'agente: telefono, nome profilo, testo, ora, direzione.
// DA VERIFICARE all'attivazione: il formato degli eventi "echo" dei messaggi mandati dall'app
// WhatsApp Business (coexistence): qui sono gestiti in modo difensivo.

const VERIFY = Deno.env.get("WA_VERIFY_TOKEN") ?? "";
const SECRET = Deno.env.get("WA_APP_SECRET") ?? "";
const SB_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SB_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";

async function firmaValida(body: string, header: string | null): Promise<boolean> {
  if (!SECRET || !header?.startsWith("sha256=")) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(SECRET),
    { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(body)));
  const hex = [...sig].map((b) => b.toString(16).padStart(2, "0")).join("");
  const atteso = header.slice(7);
  if (atteso.length !== hex.length) return false;
  let diff = 0;
  for (let i = 0; i < hex.length; i++) diff |= hex.charCodeAt(i) ^ atteso.charCodeAt(i);
  return diff === 0;
}

const giornoRoma = (d: Date) =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Rome" }).format(d); // AAAA-MM-GG

type Riga = { id: string; giorno: string; tel: string; nome_profilo: string | null;
  direzione: "cliente" | "club"; testo: string | null; ricevuto_il: string };

function testoDi(m: any): string | null {
  if (m?.text?.body) return m.text.body;
  if (m?.button?.text) return m.button.text;
  if (m?.interactive?.button_reply?.title) return m.interactive.button_reply.title;
  if (m?.type) return `[${m.type}]`; // audio, immagini...: l'agente sa solo che è arrivato qualcosa
  return null;
}

function righe(payload: any): Riga[] {
  const out: Riga[] = [];
  for (const entry of payload?.entry ?? []) {
    for (const ch of entry?.changes ?? []) {
      const v = ch?.value ?? {};
      const nomi: Record<string, string> = {};
      for (const c of v.contacts ?? []) if (c?.wa_id) nomi[c.wa_id] = c?.profile?.name ?? null;
      const echo = ch?.field === "smb_message_echoes";
      for (const m of (echo ? (v.message_echoes ?? v.messages) : v.messages) ?? []) {
        const tel = echo ? m?.to : m?.from;
        if (!m?.id || !tel) continue;
        const d = new Date(Number(m.timestamp ?? 0) * 1000 || Date.now());
        out.push({ id: m.id, giorno: giornoRoma(d), tel, nome_profilo: nomi[tel] ?? null,
          direzione: echo ? "club" : "cliente", testo: testoDi(m), ricevuto_il: d.toISOString() });
      }
    }
  }
  return out;
}

Deno.serve(async (req) => {
  const url = new URL(req.url);
  if (req.method === "GET") {
    const ok = url.searchParams.get("hub.mode") === "subscribe" &&
      VERIFY && url.searchParams.get("hub.verify_token") === VERIFY;
    return ok ? new Response(url.searchParams.get("hub.challenge") ?? "") : new Response("no", { status: 403 });
  }
  if (req.method !== "POST") return new Response("metodo non ammesso", { status: 405 });

  const body = await req.text();
  if (!(await firmaValida(body, req.headers.get("x-hub-signature-256")))) {
    return new Response("firma non valida", { status: 401 });
  }
  const r = righe(JSON.parse(body));
  if (r.length) {
    const res = await fetch(`${SB_URL}/rest/v1/wa_messaggi`, {
      method: "POST",
      headers: { apikey: SB_KEY, Authorization: `Bearer ${SB_KEY}`, "Content-Type": "application/json",
        Prefer: "resolution=ignore-duplicates" },
      body: JSON.stringify(r),
    });
    if (!res.ok) return new Response("errore salvataggio", { status: 500 }); // Meta riprova
  }
  return new Response("ok");
});
