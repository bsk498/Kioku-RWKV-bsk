// What the bar says: the text of each field, and the pieces of the progress strip.

const NONE = "–";

function duration(seconds) {
  if (seconds == null || !isFinite(seconds)) return NONE;
  const t = Math.max(0, seconds);
  if (t < 60) return Math.round(t) + "s";
  if (t < 3600) return Math.round(t / 60) + "m";
  if (t >= 86400) return ">1 day";
  const minutes = Math.round(t / 60), rest = minutes % 60;
  return Math.floor(minutes / 60) + "h " + (rest < 10 ? "0" : "") + rest + "m";
}
function milliseconds(ms) {
  if (ms == null) return NONE;
  return ms < 1000 ? Math.round(ms) + " ms" : (ms / 1000).toFixed(1) + " s";
}
function clock(date, h24) {
  const h = date.getHours(), minutes = String(date.getMinutes()).padStart(2, "0");
  if (h24) return String(h).padStart(2, "0") + ":" + minutes;
  return ((h + 11) % 12 + 1) + ":" + minutes + " " + (h >= 12 ? "PM" : "AM");
}
function percent(p) { return p == null ? NONE : Math.round(100 * p) + "%"; }
function text(value) { return value == null ? NONE : String(value); }

// data (estimate.py's) as it stands now. Python's clock and the page's can differ; receivedAt is the page's when it
// got the data.
function moment(data, receivedAt, conf) {
  const now = Date.now() / 1000, there = now + data.now - receivedAt;
  const onCard = data.card_shown_at == null ? null : Math.max(0, there - data.card_shown_at);
  let remaining = data.remaining;
  if (remaining != null) {  // it goes down as this card is looked at, by what the card was to take at most
    remaining = Math.max(0, remaining - (data.card_seconds == null ? 0 : Math.min(onCard || 0, data.card_seconds)));
  }
  const elapsed = data.start ? there - data.start : 0;
  return { d: data, conf: conf, now: now, onCard: onCard, remaining: remaining, elapsed: elapsed };
}

const FIELDS = {  // the setting's name: [label, its text]
  elapsed: ["Elapsed", (m) => duration(m.elapsed)],
  remaining: ["Left", (m) => duration(m.remaining)],
  eta: ["ETA", (m) => {
    if (m.remaining == null) return NONE;
    return m.remaining >= 86400 ? ">1 day" : clock(new Date((m.now + m.remaining) * 1000), m.conf.clock_24h);
  }],
  total: ["Total", (m) => m.remaining == null ? NONE : duration(m.elapsed + m.remaining)],
  done: ["Done", (m) => String(m.d.done)],
  left: ["Cards left", (m) => m.d.counts ? String(m.d.counts[0] + m.d.counts[1] + m.d.counts[2]) : NONE],
  pace: ["Pace", (m) => {
    if (m.d.pace == null) return NONE;
    return (m.d.pace < 60 ? m.d.pace.toFixed(1) + "s" : duration(m.d.pace)) + "/card";
  }],
  cpm: ["Cards/min", (m) => m.d.done && m.elapsed >= 1 ? (60 * m.d.done / m.elapsed).toFixed(1) : NONE],
  card: ["This card", (m) => {
    if (m.onCard == null) return NONE;
    return duration(m.onCard) + (m.d.card_seconds == null ? "" : " / ~" + duration(m.d.card_seconds));
  }],
  retention: ["Retention", (m) => percent(m.d.retention)],
  retention_today: ["Retention today", (m) => percent(m.d.retention_today)],
  goal: ["Goal", (m) => {
    const goal = m.conf.daily_goal_minutes, studied = m.d.today_seconds;
    if (!(goal > 0) || studied == null) return NONE;
    return Math.round(studied / 60) + " / " + goal + "m" + (studied >= goal * 60 ? " ✓" : "");
  }],
  today: ["Today", (m) => duration(m.d.today_seconds)],
  today_cards: ["Answers today", (m) => text(m.d.today_cards)],
  streak: ["Streak", (m) => m.d.streak == null ? NONE : m.d.streak + (m.d.streak === 1 ? " day" : " days")],
  rwkvp: ["R", (m) => percent(m.d.rwkvp)],
  avgp: ["Avg R", (m) => percent(m.d.avgp)],
  pagain: ["P(Again)", (m) => percent(m.d.pagain)],
  pred: ["Predicted", (m) => {
    const p = m.d.pred;
    if (p == null) return NONE;
    return '<i class="rt-dot ' + (p >= 0.8 ? "hi" : p >= 0.5 ? "mid" : "lo") + '"></i>' + percent(p);
  }],
  load: ["Load", (m) => milliseconds(m.d.load_ms)],
  refresh: ["Queue", (m) => milliseconds(m.d.refresh_ms)],
};

function fieldsHtml(m) {
  return (m.conf.bar_fields || []).filter((key) => key in FIELDS).map((key) => {
    const [label, value] = FIELDS[key], said = value(m);
    return '<span class="rt-field"><span class="rt-label">' + label + "</span>" +
      '<span class="rt-value' + (said === NONE ? " rt-dim" : "") + '">' + said + "</span></span>";
  }).join("");
}

// Today's answers ([seconds, kind, button] each) as pieces of the strip, sized by flex-grow in seconds, and an empty
// one at the end for the time left. Answers in a row that look the same are one piece: a piece each would be a pixel
// wide at least, so a strip with more answers than pixels would look full.
function stripPieces(answers, solid) {
  const pieces = [];
  let spent = 0;
  for (const [seconds, kind, button] of answers) {
    const long = Math.max(seconds, 0.5);
    const look = solid ? "solid" : kind === "new" ? "new" : button === 1 ? "again" : kind === "lrn" ? "lrn" : "pass";
    const last = pieces[pieces.length - 1];
    if (last && last.look === look) last.long += long;
    else pieces.push({ look: look, long: long });
    spent += long;
  }
  const html = pieces.map((p) => '<i class="' + p.look + '" style="flex-grow:' + p.long.toFixed(2) + '"></i>').join("");
  return { html: html + '<b class="rt-rest"></b>', spent: spent };
}

// The last piece's flex-grow, in steps of about half a pixel: a strip that looks the same isn't touched.
function restGrow(spent, left, width) {
  const step = Math.pow(2, Math.ceil(Math.log2(Math.max(0.125, (spent + left) / Math.max(20, width || 72) / 2))));
  return (Math.round(left / step) * step).toFixed(1);
}
