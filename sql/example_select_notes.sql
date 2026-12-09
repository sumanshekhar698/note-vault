-- Example query used to verify SQLFluff (MySQL dialect).
SELECT
    n.id,
    n.title,
    n.is_pinned,
    u.email AS owner_email
FROM notes AS n
INNER JOIN users AS u
    ON n.user_id = u.id
WHERE n.is_pinned = TRUE
ORDER BY n.updated_at DESC
LIMIT 20;
