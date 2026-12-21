-- Kết nối bằng reader.env của schema A5, không dùng DB/schema baseline200.
-- Đối chiếu snapshot/hash và schema với handoff.json trước khi đọc.
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT current_database() AS database_name, current_schema() AS schema_name;
SELECT version_num AS migration_revision FROM alembic_version;
SELECT count(*) AS assets,
       count(DISTINCT asset_id) AS unique_asset_ids,
       count(DISTINCT (source, source_id)) AS unique_source_pairs
FROM assets;
SELECT asset_id, count(*) FROM assets GROUP BY asset_id HAVING count(*) > 1;
SELECT source, source_id, count(*) FROM assets
GROUP BY source, source_id HAVING count(*) > 1;
SELECT ingestion_status, model_version, index_version, count(*)
FROM assets GROUP BY ingestion_status, model_version, index_version;
SELECT count(*) FILTER (WHERE model_path IS NOT NULL) AS model_paths_set,
       count(*) FILTER (WHERE checksum IS NOT NULL) AS model_checksums_set,
       count(*) FILTER (WHERE model_version IS NOT NULL) AS model_versions_set,
       count(*) FILTER (WHERE index_version IS NOT NULL) AS index_versions_set
FROM assets;
-- Export những trường chung với source/index; không suy model checksum từ preview.
SELECT asset_id, source, source_id, source_url, author, license, name,
       description, tags, category, thumbnail_path, formats, face_count,
       model_path, checksum, ingestion_status, model_version, index_version
FROM assets ORDER BY asset_id;
COMMIT;
