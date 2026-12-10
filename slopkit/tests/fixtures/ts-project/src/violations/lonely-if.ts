export function logSign(value: number): void {
  if (value < 0) {
    console.log("negative");
  } else {
    if (value > 0) {
      console.log("positive");
    }
  }
}
