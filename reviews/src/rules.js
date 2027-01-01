// The limits a review is held to, in a module of their own: the Workers runtime treats every named
// export of the main module (index.js) as an entry point, and refuses to start when one is a number,
// an object or an array rather than a function ("Incorrect type for map entry").

export const MAX_PHOTOS = 3, MAX_TEXT = 1500, MAX_NAME = 40;
// Requests a day from one connection. The page sends one request a review, so a swimmer never meets
// these; a script that floods the queue does.
export const LIMITS = { review: 10, report: 20, remove: 30, status: 60, visit: 10, confirm: 30, illness: 4, partner: 3 };
// For everyone together. KV takes 1,000 writes a day on the free plan, two a photo, and holds 1 GB:
// at most 300 photos a day and 300 reviews waiting for the operator. Published photos accumulate;
// the operator must monitor storage and move to R2 before the store fills.
export const PHOTOS_PER_DAY = 300, MAX_PENDING = 300;
// A budget below KV's 1 GB limit, with an earlier warning. Includes space reserved by uploads
// and deletions waiting to be retried, so a failing KV operation never makes the store look empty.
export const PHOTO_STORAGE_LIMIT = 800_000_000, PHOTO_STORAGE_WARN = 640_000_000;
// Published reviews the moderation page lists, newest first; older ones by id (README).
export const PUBLISHED_LISTED = 500;
// Words that may say the water was clean or safe, or that it made someone ill, which a review of a place cannot show.
// Flagged on /moderate and never refused: "clean changing rooms" is fine. The form has the same rule (reviews.js), so
// it can say so while the review is written; a test keeps the two the same.
export const WATER_CLAIM = /\b(safe|clean|unpolluted|not polluted|no sewage|no pollution|pollution.?free|fine to drink|won.?t get (ill|sick)|(got|was|were|made (me|us)) (ill|sick|unwell)|stomach (bug|upset)|diarrh\w*|vomit\w*)\b/i;
export const REASONS = ['not-about-spot', 'rude', 'person', 'spam', 'other'];

// ---- quick notes on a visit (migrations/0003_visits.sql) ----
// The ticks a note can carry. `days`: how long after the visit it is shown (1 = that day and the next).
// `confirm`: another swimmer can say it is still so, which starts its days again from that day; the
// rest simply end. `tone` orders a spot's notes: suspected pollution or algae first, then hazards, then
// the rest, and good news last, so that a good visit never sits above, or reads as cancelling, a
// warning. The page's copy of this list (src/dipcast/site/visits.js) has the words; a test keeps the
// two the same.
export const VISIT_KINDS = {
  pollution: { days: 3, tone: 'observation' },
  algae: { days: 7, tone: 'observation' },
  steps: { days: 30, tone: 'warning', confirm: true },
  access: { days: 14, tone: 'warning', confirm: true },
  rough: { days: 2, tone: 'warning' },
  sign: { days: 30, tone: 'warning', confirm: true },
  'parking-closed': { days: 14, tone: 'info', confirm: true },
  'parking-full': { days: 1, tone: 'info' },
  jellyfish: { days: 2, tone: 'warning' },
  shallow: { days: 2, tone: 'info' },
  temp: { days: 1, tone: 'info' },   // needs a reading (TEMP_MAX)
  busy: { days: 1, tone: 'info' },
  quiet: { days: 1, tone: 'info' },
  clear: { days: 1, tone: 'good' },
  good: { days: 1, tone: 'good' },
  // The quick report: whether the swimmer got in, and a look the list did not have.
  swam: { days: 1, tone: 'good' },
  paddled: { days: 1, tone: 'good' },
  looked: { days: 1, tone: 'info' },
  murky: { days: 1, tone: 'info' },
  // Wildlife a swimmer saw (docs/DESIGN.md, "Wildlife notes from swimmers"): a sighting, not news about the water, so
  // its own tone, listed with good news after every warning. `waits`: always read by the operator first, even with no
  // words, because a note can point to a nest or a protected species; and it must say what was seen.
  wildlife: { days: 7, tone: 'nature', waits: true },
};
// Words that may point to a breeding site or a species protected from disturbance (Schedule 1 birds, Schedule 5
// animals, the species the site's wildlife tiles withhold). A note that matches is flagged on /moderate, not refused:
// "a kingfisher flew past" is fine to publish; "the kingfisher nest is in the bank by the steps" is not.
export const WILDLIFE_CHECK = /\b(nests?|nesting|eggs?|chicks?|fledgl\w*|young|cubs?|pups?|dens?|holts?|setts?|lodges?|roosts?|leks?|burrows?|spawning beds?|redds?|kingfishers?|ospreys?|otters?|beavers?|bitterns?|harriers?|peregrines?|goshawks?|hobby|hobbies|merlins?|red kites?|barn owls?|little ringed plovers?|ringed plovers?|terns?|dippers?|pearl mussels?|crayfish|water voles?|great crested newts?|bats?|natterjacks?|sand lizards?|smooth snakes?|seals? pups?|breeding|spawn\w*|eagles?|grebes?|avocets?|egrets?)\b/i;
export const MAX_VISIT_TEXT = 280, MAX_VERIFIED = 120, MAX_PENDING_VISITS = 300;
// A note of ticks alone is published as it arrives: its words are the site's own, from the list above,
// and it names no one, so there is nothing for the operator to read first, and a note about today is
// worth little two days later. Words or a photo still wait for the operator. False makes every note wait.
export const PUBLISH_TICKS_AT_ONCE = true;
// ---- reports of today's water and access (migrations/0007_today_reports.sql; TODAY_REPORTS in wrangler.toml) ----
// Notes that anyone can read within a minute are worth more to a swimmer, and to someone who wants to mislead one.
// `spot` notes a day from one connection for one place. Mobile networks put many phones behind one address, so not one.
export const SPOT_NOTES_DAY = 3;
// Ticks alone are published unread only up to this many a day, for one place and for every place together. After that
// they wait for the operator: a rush is either real news, which the operator should see, or a script.
export const SPOT_AT_ONCE = 8, ALL_AT_ONCE = 150;
// The parts of a day, and the London hour each starts: a note cannot be about a part that has not come.
export const DAY_PARTS = { morning: 0, afternoon: 12, evening: 17 };
// The warmest reading taken in each month, January first, in degrees C. Our own generous limits for open water in
// Britain and Ireland, not a record of it: they stop a typing slip or a joke from telling someone winter water is warm.
export const TEMP_MAX = [12, 12, 14, 18, 22, 26, 28, 28, 25, 20, 16, 13];
export const NOTES_NOW = 500;   // the most notes GET /visits/now gives, the newest visits first
export const VISIT_REASONS = ['not-now', 'not-about-spot', 'rude', 'person', 'spam', 'other'];

// ---- reports of illness after a swim (migrations/0004_illness.sql) ----
// Health information, so: the fewest fields that can test a forecast, counts the only thing published,
// and off until ILLNESS_REPORTS is "on" in wrangler.toml. README.md, "Illness reports", has the reasons.
// The kinds of symptom, as ticks. The page's copy (src/dipcast/site/illness.js) has the words; a test
// keeps the two the same.
export const ILLNESS_SYMPTOMS = ['gut', 'ear', 'eye', 'skin', 'other'];
// A swim at most this many days before the report: most illness from water starts within days, and an
// older swim is remembered less well.
export const ILLNESS_DAYS_BACK = 14;
// The smallest count published, for a spot and a window. Five, the k of the NHS's standard for
// publishing health data, which the ICO's anonymisation guidance cites: a count of one or two could
// name someone to anyone who knows who swam there. README.md says more.
export const ILLNESS_MIN = 5;
// A report is deleted this many days after it arrived (about 13 months): long enough to compare a whole
// summer with the forecasts after it ends, and no longer.
export const ILLNESS_KEEP_DAYS = 400;
// Reports in one day, for one spot and for everyone together: more than any real outbreak at an inland
// spot would send, few enough that a script cannot bury the counts in one day.
export const ILLNESS_SPOT_DAY = 25, ILLNESS_PER_DAY = 300;

// ---- partner sample files (migrations/0005_partner_samples.sql) ----
// A group, club or lab sends a file of results in the samples/ format (samples/README.md), version 2 for partners
// (docs/PARTNER-SAMPLES-CONTRACT-v1.md): the same format scripts/add_samples.py reads, so a file goes from the queue
// into the existing intake unchanged. The columns are src/dipcast/samples.py's COLUMNS, and the template
// docs/samples-template-v2.csv; a test keeps them the same. A version 1 file (the first 13) is accepted too. The Worker
// checks only the shape (these columns, one supplier, a row count); the operator runs add_samples.py --dry-run on the
// file before anything is used. Off until PARTNER_SAMPLES is "on".
export const SAMPLE_COLUMNS_V1 = ['spot_id', 'sampled_at', 'timezone', 'ecoli_per_100ml', 'enterococci_per_100ml', 'lab', 'ukas_accredited',
  'method', 'lab_ref', 'supplier', 'received', 'publish', 'evaluate'];
export const SAMPLE_COLUMNS = [...SAMPLE_COLUMNS_V1, 'time_known', 'site_name', 'site_lat', 'site_lon', 'site_confirmed', 'ecoli_basis',
  'enterococci_basis', 'ecoli_lower_limit', 'ecoli_upper_limit', 'enterococci_lower_limit', 'enterococci_upper_limit', 'limits_written',
  'sampler', 'licence', 'attribution', 'publish_agreed', 'evaluate_use', 'evaluate_agreed'];
// A season of weekly samples at a dozen points is about 300 rows and 100 KB; more is a file to send by email.
export const MAX_PARTNER_CSV = 256 * 1024, MAX_PARTNER_ROWS = 2000;
export const MAX_PARTNER_ORG = 120, MAX_PARTNER_NAME = 80, MAX_PARTNER_EMAIL = 254, MAX_PARTNER_MESSAGE = 1000;
// Waiting for the operator, for everyone together: a few partners a season, so a script cannot fill D1 with files.
export const MAX_PENDING_PARTNER = 30;
// Every file, with the sender's contact details, is deleted this many days after it arrived, accepted or not: long
// enough to reply, agree the permissions in writing and move an accepted file to the private folder, and no longer.
export const PARTNER_KEEP_DAYS = 90;
