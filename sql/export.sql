-- Nigel: export one area's live, RERA-registered projects from Ovi (save the "export" value as data/db.json).
-- Replace :area with the area slug, e.g. 'kharadi'. Read-only. Homes are compact rows:
-- [label, size_min, size_max, price_min, price_max]  (prices in rupees, all-in)
select json_build_object(
  'area', (select name from areas where slug = :area),
  'exported_at', now(),
  'projects', coalesce((
    select json_agg(json_build_object(
      'slug', p.slug, 'name', p.name,
      'developer', d.name, 'tagline', p.tagline,
      'rera', p.rera_number, 'possession', p.possession, 'availability', p.availability,
      'towers', p.towers, 'storeys', p.floors, 'total_units', p.total_units,
      'price_date', (p.details_reviewed_at at time zone 'Asia/Kolkata')::date,
      'configs', (select coalesce(json_agg(json_build_array(c.label, c.size_min, c.size_max, c.price_min, c.price_max) order by c.sort_order, c.price_min), '[]'::json)
        from configurations c where c.project_id = p.id),
      'highlights', (select coalesce(json_agg(a.name order by a.sort_order), '[]'::json)
        from amenities a where a.project_id = p.id)
    ) order by p.sort_order, p.name)
    from projects p left join developers d on d.id = p.developer_id
    where p.area_id = (select id from areas where slug = :area)
      and p.archived_at is null and p.is_placeholder = false and p.rera_number is not null
  ), '[]'::json)
) as export;
