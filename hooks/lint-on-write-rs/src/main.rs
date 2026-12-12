use std::io::{self, Read};

use lint_on_write::run;

fn main() {
    let mut raw = String::new();
    if io::stdin().read_to_string(&mut raw).is_err() {
        return;
    }
    if let Some(output) = run(&raw) {
        println!("{output}");
    }
}
