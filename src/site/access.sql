begin;
create schema if not exists august_access;
revoke all on schema august_access from public, anon, authenticated;
create table if not exists august_access.members(email text primary key, admin boolean not null default false);
create table if not exists august_access.codes(email text primary key references august_access.members, fingerprint text not null, expires timestamptz not null, tries int not null);
create table if not exists august_access.sessions(fingerprint text primary key, email text not null references august_access.members, expires timestamptz not null);
create table if not exists august_access.limits(k text primary key, until_at timestamptz not null, hits int not null);
create table if not exists august_access.config(id int primary key check(id=1), pepper bytea not null, worker_hash text not null);
create table if not exists august_access.mail(id uuid primary key default gen_random_uuid(),email text not null,kind text not null,subject text not null,body text not null,created timestamptz not null default now(), deadline timestamptz not null, available timestamptz not null default now(),lease uuid, attempts int not null default 0, delivered timestamptz);
alter table august_access.config add column if not exists last_mail_poll timestamptz;
insert into august_access.members values ('xxx_ona@list.ru',true) on conflict do nothing;
insert into august_access.config(id,pepper,worker_hash) values(1,extensions.gen_random_bytes(32),'ee7034d9b26c3db33df78722312562602a6d344f207d0cc3f25fb0bf2723d8a4') on conflict do nothing;
insert into storage.buckets(id,name,public) values('august-course-site','august-course-site',false) on conflict do nothing;
alter table august_access.members enable row level security;
alter table august_access.codes enable row level security;
alter table august_access.sessions enable row level security;
alter table august_access.limits enable row level security;
alter table august_access.config enable row level security;
alter table august_access.mail enable row level security;
revoke all on all tables in schema august_access from public,anon,authenticated;
create or replace function august_access.allow_hit(k1 text,max_hits int,period_sec int) returns boolean language plpgsql set search_path='' as $$
declare n int;
begin
insert into august_access.limits values(k1,now()+make_interval(secs=>period_sec),1)
on conflict(k) do update set hits=case when august_access.limits.until_at<=now() then 1 else least(august_access.limits.hits+1,max_hits+1) end,
until_at=case when august_access.limits.until_at<=now() then now()+make_interval(secs=>period_sec) else august_access.limits.until_at end returning hits into n;
return n<=max_hits;
end $$;
create or replace function public.august_gateway(op text,p jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare e text:=lower(trim(coalesce(p->>'email',''))); tok text:=coalesce(p->>'token',''); f text; principal august_access.members%rowtype;
secret bytea; worker text; code text; b bytea; c august_access.codes%rowtype; j august_access.mail%rowtype; ip text; added int;
begin
select pepper,worker_hash into strict secret,worker from august_access.config where id=1;
if op in ('mail-claim','mail-ack','upload') then
 if length(tok)<40 or encode(extensions.digest(tok,'sha256'),'hex')<>worker then return '{"error":403}'; end if;
 if op='upload' then return '{"ok":true}'; end if;
 if op='mail-ack' then
 update august_access.mail set delivered=case when p->>'success'='true' then now() else null end,
 body=case when p->>'success'='true' then '' else body end,lease=null,
 available=now()+make_interval(secs=>least(600,15*greatest(1,attempts)))
 where id=(p->>'id')::uuid and lease=(p->>'lease')::uuid and delivered is null;
 return '{"ok":true}';
 end if;
 update august_access.config set last_mail_poll=now() where id=1 and (last_mail_poll is null or last_mail_poll<now()-interval '30 seconds');
 delete from august_access.mail where deadline<=now() or delivered<now()-interval '1 day';
 update august_access.mail set lease=gen_random_uuid(),available=now()+interval '2 minutes',attempts=attempts+1
 where id=(select id from august_access.mail where delivered is null and deadline>now() and available<=now() order by created for update skip locked limit 1) returning * into j;
 if j.id is null then return '{}'; end if;
 return jsonb_build_object('id',j.id,'email',j.email,'subject',j.subject,'body',j.body,'lease',j.lease);
end if;
if op in ('request','verify','grant') and (length(e)>254 or e!~'^[^[:space:]@<>[:cntrl:]]+@[^[:space:]@<>[:cntrl:]]+\.[^[:space:]@<>[:cntrl:]]+$') then return '{"error":400}'; end if;
if op in ('request','verify') then
 ip:=encode(extensions.hmac(convert_to(coalesce(p->>'ip','?'),'UTF8'),secret,'sha256'),'hex');
 if not august_access.allow_hit(op||':'||ip,case when op='verify' then 120 else 60 end,3600) then
 if op='request' then return '{}'; else return '{"error":429}'; end if;end if;
 perform pg_advisory_xact_lock(hashtextextended('august:'||e,0));
 select * into principal from august_access.members where email=e;
 if op='request' then
 if principal.email is null or not august_access.allow_hit('email:'||e,1,60) then return '{}'; end if;
 b:=extensions.gen_random_bytes(4);
 code:=lpad(((get_byte(b,0)::bigint*16777216+get_byte(b,1)*65536+get_byte(b,2)*256+get_byte(b,3))%1000000)::text,6,'0');
 f:=encode(extensions.hmac(convert_to(e||'/'||code,'UTF8'),secret,'sha256'),'hex');
 insert into august_access.codes values(e,f,now()+interval '10 minutes',5) on conflict(email) do update set fingerprint=excluded.fingerprint,expires=excluded.expires,tries=5;
 delete from august_access.mail where email=e and kind='code' and delivered is null;
 insert into august_access.mail(email,kind,subject,body,deadline) values(e,'code','Код входа в курс Тани','Ваш код для входа: '||code||E'\nВведите его на https://tony-august.github.io/ в течение 10 минут.',now()+interval '10 minutes');
 delete from august_access.limits where until_at<now()-interval '1 day';
 delete from august_access.sessions where expires<=now();
 return '{}';
 end if;
 select * into c from august_access.codes where email=e for update;
 if c.email is null or c.tries<=0 or c.expires<=now() or principal.email is null then return '{"error":401}'; end if;
 if c.fingerprint<>encode(extensions.hmac(convert_to(e||'/'||coalesce(p->>'code',''),'UTF8'),secret,'sha256'),'hex') then
 update august_access.codes set tries=tries-1 where email=e;return '{"error":401}';end if;
 delete from august_access.codes where email=e;
 tok:=encode(extensions.gen_random_bytes(32),'hex');f:=encode(extensions.digest(tok,'sha256'),'hex');
 insert into august_access.sessions values(f,e,now()+interval '30 days');
 return jsonb_build_object('token',tok,'user',jsonb_build_object('email',e,'admin',principal.admin));
end if;
f:=encode(extensions.digest(tok,'sha256'),'hex');
select m.* into principal from august_access.members m join august_access.sessions s on s.email=m.email where s.fingerprint=f and s.expires>now();
if op='me' then return jsonb_build_object('user',case when principal.email is not null then to_jsonb(principal) end,'mailReady',coalesce((select last_mail_poll>now()-interval '2 minutes' from august_access.config where id=1),false));end if;
if principal.email is null then return '{"error":401}'; end if;
if op='logout' then delete from august_access.sessions where fingerprint=f;return '{}';end if;
if op='course' then return '{"ok":true}';end if;
if op='grant' and principal.admin then
 insert into august_access.members(email) values(e) on conflict do nothing;get diagnostics added=row_count;
 if added=1 then insert into august_access.mail(email,kind,subject,body,deadline) values(e,'invite','Таня открыла вам курс массажа','Здравствуйте! Для вас открыт курс массажа Татьяны Август. Откройте https://tony-august.github.io/ и нажмите «Войти». Введите эту почту и получите одноразовый код.',now()+interval '7 days');end if;
 return jsonb_build_object('queued',added=1);
end if;
return '{"error":403}';
end $$;
revoke all on function august_access.allow_hit(text,int,int) from public,anon,authenticated;
revoke all on function public.august_gateway(text,jsonb) from public,anon,authenticated;
grant execute on function public.august_gateway(text,jsonb) to service_role;
commit;
