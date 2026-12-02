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
