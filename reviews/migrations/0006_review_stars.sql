-- Stars for the place, 1 to 5: the setting, getting in, parking and crowds, never the water (docs/DESIGN.md, "Reviews
-- with stars"). NULL for a review sent before stars, or by a page that did not ask for them: it still counts in the
-- share who would swim there again, and never in the star score.
ALTER TABLE reviews ADD COLUMN stars INTEGER CHECK (stars BETWEEN 1 AND 5);
