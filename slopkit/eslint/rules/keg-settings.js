// What kegConfig passes to the keg rules as settings.keg (read from slop.config.json).

const NO_SETTINGS = { root: "", ticketPrefixes: [], timers: { allow: [] } };
const DEFAULT_TIMER_ADVICE = "the repo's scheduler or retry module";

export function kegSettings(context) {
  return { ...NO_SETTINGS, ...(context.settings.keg ?? {}) };
}

export function timerAdvice(settings) {
  return settings.timers?.use_instead ?? DEFAULT_TIMER_ADVICE;
}
