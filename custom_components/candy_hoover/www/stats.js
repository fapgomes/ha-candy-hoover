// Figures of the washes Home Assistant recorded, for the statistics of the card.

/** How many programs the statistics list. */
const PROGRAMS = 5;

/** The temperature band of a wash, as the machine's own counters split them. */
function band(temperature) {
  if (temperature === 0) return "cold";
  if (temperature <= 30) return "up_to_30";
  if (temperature < 60) return "up_to_50";
  return "from_60";
}

/**
 * Counts, times, programs and temperatures of the washes. Programs and
 * temperatures count the finished washes only, so that a wash stopped at once
 * does not make a program look used.
 */
export function washStatistics(washes) {
  const finished = washes.filter((wash) => wash.result === "finished");
  const stopped = washes.filter((wash) => wash.result === "stopped");
  const minutes = (list) => list.reduce((sum, wash) => sum + wash.minutes, 0);

  const counts = new Map();
  for (const wash of finished) {
    if (!wash.appRecipe && !wash.programName) continue;
    const key = wash.appRecipe ? "\u0000recipe" : wash.programName;
    const entry = counts.get(key) ?? { name: wash.appRecipe ? null : wash.programName, appRecipe: wash.appRecipe, count: 0 };
    entry.count += 1;
    counts.set(key, entry);
  }
  const programs = [...counts.values()]
    .sort((a, b) => b.count - a.count || Number(a.appRecipe) - Number(b.appRecipe) || (a.name ?? "").localeCompare(b.name ?? ""))
    .slice(0, PROGRAMS);

  const temperatures = { cold: 0, up_to_30: 0, up_to_50: 0, from_60: 0 };
  for (const wash of finished) {
    if (wash.temperature !== null) temperatures[band(wash.temperature)] += 1;
  }

  return {
    finished: finished.length,
    stopped: stopped.length,
    averageMinutes: finished.length ? Math.round(minutes(finished) / finished.length) : null,
    totalMinutes: minutes(finished) + minutes(stopped),
    programs,
    temperatures,
  };
}

/**
 * The cycles the integration counted itself, from its Cycles sensor: the total,
 * since when, and the programs most used first. Null without the sensor.
 */
export function cycleCounts(stateObj) {
  const total = Number(stateObj?.state);
  if (!stateObj || stateObj.state === "" || !Number.isInteger(total)) return null;
  const { since, programs } = stateObj.attributes ?? {};
  const start = typeof since === "string" ? new Date(since) : null;
  const list = (Array.isArray(programs) ? programs : [])
    .map((entry) => ({
      name: entry.name ?? null,
      appRecipe: Boolean(entry.recipe),
      program: entry.program ?? null,
      count: Number(entry.cycles) || 0,
    }))
    .sort((a, b) => b.count - a.count)
    .slice(0, PROGRAMS);
  return { total, since: start && !Number.isNaN(start.getTime()) ? start : null, programs: list };
}
