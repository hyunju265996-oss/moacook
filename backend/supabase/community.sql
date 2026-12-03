-- 모아쿡 커뮤니티: Supabase 대시보드 → SQL Editor 에 붙여넣고 Run (한 번만)
create table if not exists community_posts (
  id uuid primary key default gen_random_uuid(),
  nickname text not null check (char_length(nickname) between 2 and 12),
  device text not null,                       -- 작성한 기기의 해시(삭제 권한 확인용, 화면에는 내보내지 않음)
  title text not null check (char_length(title) between 1 and 60),
  body text not null check (char_length(body) between 1 and 1000),
  created_at timestamptz not null default now()
);
create table if not exists community_comments (
  id uuid primary key default gen_random_uuid(),
  post_id uuid not null references community_posts(id) on delete cascade,
  nickname text not null check (char_length(nickname) between 2 and 12),
  device text not null,
  body text not null check (char_length(body) between 1 and 400),
  created_at timestamptz not null default now()
);
create index if not exists community_posts_created on community_posts (created_at desc);
create index if not exists community_comments_post on community_comments (post_id, created_at);
-- 서버(service key)만 읽고 쓰게 한다: RLS를 켜고 정책을 만들지 않으면 anon 키로는 접근할 수 없다.
alter table community_posts enable row level security;
alter table community_comments enable row level security;
