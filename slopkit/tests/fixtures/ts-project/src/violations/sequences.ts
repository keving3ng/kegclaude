let calls = 0;

function bump(): number {
  calls += 1;
  return calls;
}

export function bumpTwice(): number {
  return bump(), bump();
}
