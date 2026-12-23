-- Reports of today's water and access (docs/DESIGN.md, "Today at the water"): what a note on a visit needs to be useful
-- within the hour. Both are empty on notes sent before this, or by a page that does not ask.
ALTER TABLE visits ADD COLUMN part TEXT CHECK (part IN ('morning', 'afternoon', 'evening'));   -- the part of the day, London time
ALTER TABLE visits ADD COLUMN temp REAL CHECK (temp BETWEEN 0 AND 30);                         -- °C on the swimmer's own thermometer
