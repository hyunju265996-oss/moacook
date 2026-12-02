-- 이미 적재된 식품안전나라 이미지에 이용허락(제한 없음, data.go.kr/data/15060073) 기록
update recipe_images
   set license = '이용허락범위 제한 없음 (data.go.kr 15060073)',
       credit  = '식품의약품안전처 식품안전나라'
 where license is null and credit like '식품안전나라%';
