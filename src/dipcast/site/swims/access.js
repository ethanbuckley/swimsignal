// The sixteen lakes in the Lake District National Park Authority's own guide, read on 25 December 2026.
// in: 1 = counts in the challenge. A lake is in only if the authority says swimming is allowed there and no official bathing water on it is rated poor.
(function () {
const G = 'https://lakedistrict.gov.uk/explore/things-to-do/on-the-water/lakes-activities-guide/', S = 'https://www.lakedistrict.gov.uk/visiting/things-to-do/water/swimming';
const boats = 'Motorboats and sailing boats use this lake. The authority says to swim along the shore, wear a bright hat and tow a float.';
const quiet = 'The authority counts this among the quieter lakes, with few or no motorboats.';
const LAKES = [
  { id: 'bassenthwaite', n: 'Bassenthwaite Lake', in: 1, says: 'Swimming: yes', note: 'It is a national nature reserve. There are some motorboats, and the authority says no diving.' },
  { id: 'brothers', n: 'Brothers Water', in: 1, says: 'Swimming: yes', note: 'Boats, kayaks and paddleboards are not allowed here.' },
  { id: 'buttermere', n: 'Buttermere', in: 1, says: 'Swimming: yes', note: quiet },
  { id: 'coniston', n: 'Coniston Water', in: 1, says: 'Swimming: yes', note: boats },
  { id: 'crummock', n: 'Crummock Water', in: 1, says: 'Swimming: yes', note: quiet },
  { id: 'grasmere', n: 'Grasmere', in: 1, says: 'Swimming: yes', note: 'There is no access to the islands.' },
  { id: 'loweswater', n: 'Loweswater', in: 1, says: 'Swimming: yes', note: quiet },
  { id: 'rydal', n: 'Rydal Water', in: 1, says: 'Swimming: yes. Individual recreational swimming only', note: 'That means people swimming for themselves, not an organised or paid event.' },
  { id: 'ullswater', n: 'Ullswater', in: 1, says: 'Swimming: yes', note: boats },
  { id: 'wastwater', n: 'Wastwater', in: 1, says: 'Swimming: yes', note: quiet },
  { id: 'windermere', n: 'Windermere', in: 1, says: 'Swimming: yes', note: boats },
  { id: 'derwentwater', n: 'Derwentwater', in: 0, says: 'Swimming: yes', why: 'Swimming is allowed, but the one official bathing water on it, Crow Park, is rated poor for 2026. A poor rating brings official advice against bathing there.', u: 'https://environment.data.gov.uk/bwq/profiles/profile.html?site=ukd1101-45800', by: 'Environment Agency' },
  { id: 'ennerdale', n: 'Ennerdale Water', in: 0, says: 'Swimming: no', why: 'Swimming is not allowed.', u: S },
  { id: 'esthwaite', n: 'Esthwaite Water', in: 0, says: '', why: 'It is run as a private fishery. The authority does not say that you may swim.', u: G },
  { id: 'haweswater', n: 'Haweswater', in: 0, says: 'Swimming: no', why: 'It is a reservoir. Swimming is not allowed.', u: S },
  { id: 'thirlmere', n: 'Thirlmere', in: 0, says: 'Swimming: no', why: 'It is a reservoir. Swimming is not allowed.', u: S },
];
const A = { LAKES, IN: LAKES.filter(l => l.in), OUT: LAKES.filter(l => !l.in), READ: '25 December 2026', GUIDE: G };
if (typeof window === 'object') window.ACCESS = A; if (typeof module === 'object') module.exports = A;
})();
