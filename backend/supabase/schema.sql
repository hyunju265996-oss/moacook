-- 모아쿡 Supabase(PostgreSQL) 스키마 — 설계안. 실제 프로젝트에 적용해 검증하지 않았습니다.
create extension if not exists vector;
create extension if not exists pg_trgm;

create table recipes (
  id uuid primary key default gen_random_uuid(),
  title text not null,
  description text,
  cuisine text,
  category text,
  difficulty text check (difficulty in ('쉬움','보통','어려움')),
  cook_minutes int check (cook_minutes > 0),
  servings int check (servings > 0),
  source_type text not null check (source_type in ('own','mafra','spoonacular','user')),
  external_id text,
  created_at timestamptz default now(),
  unique (source_type, external_id)
);
create index recipes_title_trgm on recipes using gin (title gin_trgm_ops);

create table recipe_ingredients (
  id bigserial primary key,
  recipe_id uuid not null references recipes(id) on delete cascade,
  grp text default '재료',
  name text not null,
  amount numeric not null check (amount > 0),   -- 규칙 5-7: 숫자 필수 ('약간' 금지)
  unit text not null,
  sort_order int default 0
);

create table recipe_steps (
  id bigserial primary key,
  recipe_id uuid not null references recipes(id) on delete cascade,
  step_no int not null,
  body text not null,
  timer_seconds int check (timer_seconds is null or timer_seconds > 0),
  unique (recipe_id, step_no)
);

create table recipe_images (
  id bigserial primary key,
  recipe_id uuid not null references recipes(id) on delete cascade,
  step_no int,                                   -- null이면 완성 사진
  url text not null,
  image_type text not null check (image_type in ('real_photo','illustration')),
  license text,                                  -- 출처·라이선스 확인 전에는 null → 앱에서 숨김
  credit text
);

create table recipe_sources (
  id bigserial primary key,
  recipe_id uuid not null references recipes(id) on delete cascade,
  provider text not null,
  url text,
  license text,
  fetched_at timestamptz default now()
);

create table allergens (
  id smallserial primary key,
  code text unique not null,                     -- egg, milk, wheat, peanut ...
  label_ko text not null
);
create table recipe_allergens (
  recipe_id uuid references recipes(id) on delete cascade,
  allergen_id smallint references allergens(id),
  verified boolean not null default false,       -- 검증 전 표시는 '확인 필요'로만 노출
  primary key (recipe_id, allergen_id)
);

create table profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  nickname text,
  created_at timestamptz default now()
);
create table user_allergies (                    -- 민감 정보
  user_id uuid references profiles(id) on delete cascade,
  allergen_id smallint references allergens(id),
  primary key (user_id, allergen_id)
);
create table saved_recipes (
  user_id uuid references profiles(id) on delete cascade,
  recipe_id uuid references recipes(id) on delete cascade,
  version_note text,
  saved_at timestamptz default now(),
  primary key (user_id, recipe_id)
);
create table cooking_sessions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references profiles(id) on delete cascade,
  recipe_id uuid not null references recipes(id),
  servings int,
  current_step int default 1,
  status text default 'active' check (status in ('active','done','abandoned')),
  started_at timestamptz default now(),
  finished_at timestamptz
);
create table cooking_history (
  id bigserial primary key,
  user_id uuid not null references profiles(id) on delete cascade,
  session_id uuid references cooking_sessions(id),
  recipe_id uuid references recipes(id),
  rating int check (rating between 1 and 5),
  memo text,
  done_at timestamptz default now()
);
create table chat_messages (
  id bigserial primary key,
  user_id uuid not null references profiles(id) on delete cascade,
  session_id uuid references cooking_sessions(id),
  role text check (role in ('user','assistant')),
  content text not null,
  surfaces jsonb,                                -- A2UI 카드 JSON
  created_at timestamptz default now()
);

-- RAG
create table recipe_chunks (
  id bigserial primary key,
  recipe_id uuid not null references recipes(id) on delete cascade,
  step_no int,
  kind text check (kind in ('overview','ingredients','step','tip')),
  content text not null,
  embedding vector(1536)                          -- 모델 차원에 맞춰 조정
);
create index recipe_chunks_emb on recipe_chunks using hnsw (embedding vector_cosine_ops);

-- 보안: RLS
alter table profiles enable row level security;
alter table user_allergies enable row level security;
alter table saved_recipes enable row level security;
alter table cooking_sessions enable row level security;
alter table cooking_history enable row level security;
alter table chat_messages enable row level security;
create policy own_profile on profiles for all using (id = auth.uid()) with check (id = auth.uid());
create policy own_allergies on user_allergies for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy own_saved on saved_recipes for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy own_sessions on cooking_sessions for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy own_history on cooking_history for all using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy own_chat on chat_messages for all using (user_id = auth.uid()) with check (user_id = auth.uid());
-- 레시피 계열은 읽기 공개, 쓰기는 서버(service role)만
alter table recipes enable row level security;
create policy recipes_read on recipes for select using (true);

-- 서버(service_role)가 테이블을 읽고 쓸 수 있게 권한 부여. (공개 anon에는 주지 않는다)
-- 새 Supabase 프로젝트는 SQL로 만든 테이블에 권한을 자동으로 주지 않을 수 있다.
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;

-- 레시피 계열 테이블: 읽기 공개, 쓰기는 서버(service_role)만. 이미지는 라이선스 확인분만 공개.
alter table recipe_ingredients enable row level security;
alter table recipe_steps enable row level security;
alter table recipe_images enable row level security;
alter table recipe_sources enable row level security;
alter table recipe_allergens enable row level security;
alter table recipe_chunks enable row level security;
alter table allergens enable row level security;
create policy read_all on recipe_ingredients for select using (true);
create policy read_all on recipe_steps for select using (true);
create policy read_all on recipe_sources for select using (true);
create policy read_all on recipe_allergens for select using (true);
create policy read_all on recipe_chunks for select using (true);
create policy read_all on allergens for select using (true);
create policy read_licensed on recipe_images for select using (license is not null);
-- 재료로 레시피 찾기: 입력한 재료가 많이 들어간 순, 같으면 레시피 재료 대비 비율이 높은 순.
-- 알러지 추정 코드(exclude_allergens)가 걸린 레시피는 제외한다. 실행: SQL Editor에 붙여 넣고 Run.
create or replace function recipes_by_ingredients(
  items text[],
  exclude_allergens text[] default '{}',
  max_results int default 10
)
returns table (id uuid, title text, category text, matched int, total int, matched_names text[])
language sql stable as $$
  with m as (
    select ri.recipe_id, it as item, ri.name
    from recipe_ingredients ri
    join unnest(items) it on ri.name ilike '%' || it || '%'
  ),
  agg as (
    select m.recipe_id,
           count(distinct m.item)::int as matched,
           array_agg(distinct m.name) as matched_names
    from m group by m.recipe_id
  )
  select r.id, r.title, r.category, a.matched,
         (select count(*)::int from recipe_ingredients x where x.recipe_id = r.id) as total,
         a.matched_names
  from agg a
  join recipes r on r.id = a.recipe_id
  where not exists (
    select 1 from recipe_allergens ra join allergens al on al.id = ra.allergen_id
    where ra.recipe_id = r.id and al.code = any(exclude_allergens)
  )
  order by a.matched desc,
           a.matched::float / greatest((select count(*) from recipe_ingredients x where x.recipe_id = r.id), 1) desc,
           r.title
  limit least(max_results, 50);
$$;
grant execute on function recipes_by_ingredients(text[], text[], int) to service_role;
