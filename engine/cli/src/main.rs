//! CLI du moteur (squelette V1.0).

use clap::Parser;

/// Interface en ligne de commande du moteur.
#[derive(Parser, Debug)]
#[command(version, about)]
struct Args {
    /// Graine du generateur aleatoire.
    #[arg(long, default_value_t = 0)]
    seed: u64,
}

fn describe(args: &Args) -> String {
    format!("engine {} seed={}", twin_core::version(), args.seed)
}

fn main() -> anyhow::Result<()> {
    let args = Args::parse();
    println!("{}", describe(&args));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn describe_contient_graine() {
        let args = Args { seed: 42 };
        assert_eq!(describe(&args), "engine 0.1.0 seed=42");
    }
}
