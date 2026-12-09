-- Supabase / Postgres: tabelle di Boost. Eseguire tutto nello SQL editor del progetto (regione UE).
-- Accesso: lo script sul PC del club usa la service key (bypassa RLS).
-- La pagina web usa la anon key + login con magic link: solo le email in `staff` leggono e aggiornano,
-- e solo i campi di lavoro (vincolo imposto dai trigger in fondo).

-- ---------------------------------------------------------------- staff
create table if not exists public.staff (
  email text primary key,
  ruolo text not null default 'club_manager'
);
alter table public.staff enable row level security;  -- nessuna policy: dalla pagina non si legge

create or replace function public.is_staff() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.staff s where lower(s.email) = lower(auth.jwt() ->> 'email'))
$$;

-- ---------------------------------------------------------------- tasks
create table if not exists public.tasks (
  id            text primary key,               -- AAAAMMGG-sez-cognome-xxxx
  giorno        date not null,
  sez           text not null check (sez in ('prova','followup','webofferta','client','carrello','pagamento','inattivo','richiamo')),
  origine       text,                           -- per sez = 'richiamo': sezione da cui nasce
  ordine        int  not null default 0,
  tentativo     int,                            -- n° del contatto nel percorso (1 = primo)
  nome          text not null,
  tel           text,
  email         text,
  pid           text,                           -- id profilo MyH4C (24 hex)
  tag           text[] not null default '{}',
  contesto      text,                           -- riassunto per Chiara (3 righe)
  msg           text,
  fonte_msg     text,                           -- 'ai' | 'template'
  fatto         boolean not null default false,
  fatto_alle    timestamptz,
  esito         text not null default '',
  esito_alle    timestamptz,
  commento      text not null default '',
  commento_alle timestamptz,
  richiamo      date,                           -- calendario: quando ricontattare
  sync          timestamptz,                    -- ultima scrittura su MyH4C (null = da fare)
  sync_errore   text,
  sync_n        int not null default 0,         -- quante volte è stata scritta (>0 = aggiornamento)
  creato_il     timestamptz not null default now(),
  aggiornato_il timestamptz not null default now()
);
create index if not exists tasks_giorno on public.tasks (giorno);
create index if not exists tasks_richiamo on public.tasks (richiamo) where richiamo is not null;
create index if not exists tasks_email on public.tasks (email);
alter table public.tasks enable row level security;

drop policy if exists "staff legge" on public.tasks;
create policy "staff legge" on public.tasks for select using (public.is_staff());
drop policy if exists "staff aggiorna" on public.tasks;
create policy "staff aggiorna" on public.tasks for update using (public.is_staff()) with check (public.is_staff());

-- ---------------------------------------------------------------- percorsi (cadenze dei ricontatti)
create table if not exists public.percorsi (
  id              text primary key,             -- sez|email (o pid:/nome:)
  sez             text not null,
  chiave          text not null,
  email           text,
  pid             text,
  nome            text,
  tel             text,
  inizio          date not null,
  tentativi       int  not null default 0,
  ultimo_contatto date,
  prossimo        date,
  stato           text not null default 'attivo' check (stato in ('attivo','chiuso','parcheggiato')),
  forzato         boolean not null default false, -- true = data scelta da Chiara (calendario)
  motivo          text,
  nota            text,
  aggiornato_il   timestamptz not null default now()
);
create index if not exists percorsi_prossimo on public.percorsi (prossimo) where stato = 'attivo';
alter table public.percorsi enable row level security;
drop policy if exists "staff legge" on public.percorsi;
create policy "staff legge" on public.percorsi for select using (public.is_staff());

-- ---------------------------------------------------------------- WhatsApp
-- messaggi ricevuti dal webhook (solo service key: la pagina non li legge)
create table if not exists public.wa_messaggi (
  id           text primary key,                -- id messaggio di WhatsApp
  giorno       date not null,
  tel          text not null,
  nome_profilo text,
  direzione    text not null check (direzione in ('cliente','club')),
  testo        text,
  ricevuto_il  timestamptz not null
);
create index if not exists wa_giorno on public.wa_messaggi (giorno);
alter table public.wa_messaggi enable row level security;

-- commenti proposti dall'agente serale
create table if not exists public.commenti_agente (
  id          text primary key,                 -- AAAAMMGG-<ultime 9 cifre tel>
  giorno      date not null,
  task_id     text references public.tasks(id) on delete set null,
  nome        text,
  email       text,
  pid         text,
  testo       text not null,
  esito       text not null default '',
  richiamo    date,
  motivo      text,
  stato       text not null default 'proposta' check (stato in ('proposta','approvato','rifiutato')),
  deciso_alle timestamptz,
  sync        timestamptz,
  sync_errore text,
  creato_il   timestamptz not null default now()
);
alter table public.commenti_agente enable row level security;
drop policy if exists "staff legge" on public.commenti_agente;
create policy "staff legge" on public.commenti_agente for select using (public.is_staff());
drop policy if exists "staff decide" on public.commenti_agente;
create policy "staff decide" on public.commenti_agente for update using (public.is_staff()) with check (public.is_staff());

-- ---------------------------------------------------------------- vincoli sulle colonne
-- Postgres non limita le colonne nelle policy: lo fanno questi trigger. La service key (script) passa sempre.
create or replace function public.tasks_solo_campi_lavoro() returns trigger
language plpgsql as $$
declare
  lavoro text[] := array['msg','fatto','fatto_alle','esito','esito_alle','commento','commento_alle',
                         'richiamo','sync','aggiornato_il'];
begin
  new.aggiornato_il := now();
  if coalesce(auth.role(), '') = 'service_role' then
    return new;
  end if;
  if (to_jsonb(new) - lavoro) is distinct from (to_jsonb(old) - lavoro) then
    raise exception 'Dalla pagina si possono modificare solo messaggio, fatto, esito, commento e richiamo';
  end if;
  if new.sync is not null and new.sync is distinct from old.sync then
    raise exception 'sync lo scrive solo Boost (dalla pagina si può solo azzerare)';
  end if;
  return new;
end $$;
drop trigger if exists tasks_campi_lavoro on public.tasks;
create trigger tasks_campi_lavoro before update on public.tasks
  for each row execute function public.tasks_solo_campi_lavoro();

create or replace function public.commenti_agente_solo_decisione() returns trigger
language plpgsql as $$
declare
  lavoro text[] := array['testo','esito','richiamo','stato','deciso_alle'];
begin
  if coalesce(auth.role(), '') = 'service_role' then
    return new;
  end if;
  if (to_jsonb(new) - lavoro) is distinct from (to_jsonb(old) - lavoro) then
    raise exception 'Dalla pagina si può solo approvare, modificare il testo o rifiutare';
  end if;
  if old.sync is not null then
    raise exception 'Commento già riportato su MyH4C';
  end if;
  return new;
end $$;
drop trigger if exists commenti_agente_decisione on public.commenti_agente;
create trigger commenti_agente_decisione before update on public.commenti_agente
  for each row execute function public.commenti_agente_solo_decisione();

create or replace function public.percorsi_touch() returns trigger language plpgsql as $$
begin new.aggiornato_il := now(); return new; end $$;
drop trigger if exists percorsi_aggiornato on public.percorsi;
create trigger percorsi_aggiornato before update on public.percorsi
  for each row execute function public.percorsi_touch();

-- Dopo l'esecuzione: inserire l'email di Chiara (e di Andrea se serve)
-- insert into public.staff (email) values ('email-di-chiara@...');
