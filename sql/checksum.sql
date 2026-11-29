-- Nigel: per-project checksum straight from Ovi, to compare with build.py's CHECKSUM lines.
-- Replace :area with the area slug. Read-only.
select p.slug, count(c.*) as homes, coalesce(sum(c.price_min + coalesce(c.price_max, c.price_min)), 0) as price_sum
from projects p left join configurations c on c.project_id = p.id
where p.area_id = (select id from areas where slug = :area) and p.archived_at is null and p.is_placeholder = false and p.rera_number is not null
group by p.slug order by p.slug;
