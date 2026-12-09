//! Companion demo for "Search, Discovery, and Answers", chapter 10
//! (ch10-matching-graphs-standing.adoc, sections ch10-aoee-encodings and
//! ch10-aoee-lsm).
//!
//! Everything here calls AOEE's own `aoee-core` encoders (pinned commit, see
//! external/versions.env). The book's figures were drawn from byte-exact
//! re-implementations; this program checks them against the real code.
//!
//! Sections:
//!   1. The eight-ID example from the figure ch10-fig-aoee-encodings
//!   2. The strategy-selection rule at its boundaries
//!   3. Bytes per edge for 10,000 random sorted IDs as the mean gap grows
//!   4. Time-ordered generated IDs versus dense ordinals
//!   5. The Roaring tier and 64-bit IDs (round-trip check)
//!   6. Which encodings a list grown one edge at a time actually uses

use aoee_core::compaction::CompactionConfig;
use aoee_core::encoding::{encode_with_strategy, EncodedList, EncodingStrategy};
use aoee_core::{EntityId, EntityType, PostingEncoder, PostingList};
use aoee_core::encoding::AutoEncoder;
use rand::rngs::StdRng;
use rand::{Rng, SeedableRng};
use std::collections::BTreeMap;

const ALL: [EncodingStrategy; 4] = [
    EncodingStrategy::SmallVec,
    EncodingStrategy::DeltaVarint,
    EncodingStrategy::BlockPacked,
    EncodingStrategy::Roaring,
];

fn name(s: EncodingStrategy) -> &'static str {
    match s {
        EncodingStrategy::SmallVec => "SmallVec",
        EncodingStrategy::DeltaVarint => "DeltaVarint",
        EncodingStrategy::BlockPacked => "BlockPacked",
        EncodingStrategy::Roaring => "Roaring",
    }
}

fn users(raw: &[u64]) -> Vec<EntityId> {
    raw.iter().map(|&r| EntityId::new(EntityType::User, r)).collect()
}

fn encode(ids: &[EntityId], s: EncodingStrategy) -> EncodedList {
    encode_with_strategy(ids, s).expect("encode")
}

fn bytes_of(e: &EncodedList) -> Vec<u8> {
    match e {
        EncodedList::SmallVec(v) => v.iter().flat_map(|id| id.as_raw().to_le_bytes()).collect(),
        EncodedList::DeltaVarint(b) | EncodedList::BlockPacked(b) => b.clone(),
        EncodedList::Roaring(r) => {
            let mut out = Vec::new();
            r.serialize_into(&mut out).expect("serialize");
            out
        }
    }
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{:02X}", x)).collect::<Vec<_>>().join(" ")
}

fn roundtrips(ids: &[EntityId], e: &EncodedList) -> bool {
    AutoEncoder::decode(e).map(|d| d == ids).unwrap_or(false)
}

fn verdict(measured: f64, book: f64, tol: f64) -> &'static str {
    if (measured - book).abs() <= tol { "matches" } else { "DIFFERS" }
}

/// `n` distinct sorted IDs drawn uniformly from [0, n*gap).
fn random_sorted(rng: &mut StdRng, n: usize, gap: u64) -> Vec<u64> {
    let range = n as u64 * gap;
    if gap == 1 {
        return (0..n as u64).collect();
    }
    let mut v: Vec<u64> = rand::seq::index::sample(rng, range as usize, n)
        .into_iter()
        .map(|x| x as u64)
        .collect();
    v.sort_unstable();
    v
}

fn section(t: &str) {
    println!("\n{}\n{}", t, "=".repeat(t.len()));
}

fn main() {
    // ------------------------------------------------------------------
    section("1. The eight-ID example (book figure ch10-fig-aoee-encodings)");
    let raw = [1_000u64, 1_005, 1_007, 1_010, 1_050, 1_300, 17_000, 70_000];
    println!("IDs: {:?}", raw);
    let ids = users(&raw);
    let book = [("SmallVec", 64usize), ("DeltaVarint", 14), ("BlockPacked", 30), ("Roaring", 40)];
    println!("{:<12} {:>6} {:>6}  {:<8}  bytes", "encoding", "AOEE", "book", "");
    for (s, (_, b)) in ALL.iter().zip(book.iter()) {
        let e = encode(&ids, *s);
        let sz = e.size_bytes();
        let shown = if *s == EncodingStrategy::SmallVec { "(8-byte little-endian IDs)".to_string() } else { hex(&bytes_of(&e)) };
        println!("{:<12} {:>6} {:>6}  {:<8}  {}", name(*s), sz, b, verdict(sz as f64, *b as f64, 0.0), shown);
    }

    // ------------------------------------------------------------------
    section("2. EncodingStrategy::select at its boundaries");
    let cases: Vec<(&str, Vec<u64>, &str)> = vec![
        ("127 consecutive IDs", (0..127).collect(), "SmallVec"),
        ("128 consecutive IDs", (0..128).collect(), "DeltaVarint"),
        ("4,096 consecutive IDs", (0..4096).collect(), "DeltaVarint (book: exactly 4,096 stays DeltaVarint)"),
        ("4,097 consecutive IDs (density 1.0)", (0..4097).collect(), "Roaring"),
        ("4,097 IDs, gap 1,000 (density 0.001)", (0..4097).map(|i| i * 1000).collect(), "BlockPacked"),
        ("100,001 IDs, gap 1,000 (density 0.001)", (0..100_001).map(|i| i * 1000).collect(), "Roaring (len > 100,000)"),
    ];
    for (label, raw, expect) in cases {
        let s = EncodingStrategy::select(&users(&raw));
        println!("{:<42} -> {:<12} book/code reading: {}", label, name(s), expect);
    }

    // ------------------------------------------------------------------
    section("3. Bytes per edge, 10,000 random sorted IDs (book figure ch10-fig-aoee-costs, left)");
    println!("seed 7, IDs drawn uniformly without replacement from [0, 10,000 x gap)");
    println!("{:>9} {:>9} {:>12} {:>12} {:>9}  {:<12} {}", "mean gap", "SmallVec", "DeltaVarint", "BlockPacked", "Roaring", "auto picks", "Roaring round-trip");
    let mut rng = StdRng::seed_from_u64(7);
    let n = 10_000usize;
    let gaps = [1u64, 2, 4, 8, 10, 16, 32, 64, 100, 1_000, 10_000, 100_000, 150_000, 400_000, 1_000_000];
    let mut sweep: BTreeMap<u64, [f64; 4]> = BTreeMap::new();
    for &g in &gaps {
        let ids = users(&random_sorted(&mut rng, n, g));
        let mut row = [0f64; 4];
        let mut rt = true;
        for (i, s) in ALL.iter().enumerate() {
            let e = encode(&ids, *s);
            row[i] = e.size_bytes() as f64 / n as f64;
            if *s == EncodingStrategy::Roaring { rt = roundtrips(&ids, &e); }
        }
        sweep.insert(g, row);
        let auto = EncodingStrategy::select(&ids);
        println!("{:>9} {:>9.2} {:>12.2} {:>12.2} {:>9.2}  {:<12} {}", g, row[0], row[1], row[2], row[3], name(auto),
                 if rt { "ok" } else { "FAILS (IDs >= 2^32 truncated)" });
    }
    println!("\nBook claims checked against this run:");
    let bp1 = sweep[&1][2];
    println!("  gap 1:   BlockPacked {:.2} B/edge          (book 0.14)  {}", bp1, verdict(bp1, 0.14, 0.01));
    let (bp100, dv100) = (sweep[&100][2], sweep[&100][1]);
    println!("  gap 100: BlockPacked {:.2} vs DeltaVarint {:.2} (book 1.21 vs 1.28)  {}", bp100, dv100,
             if (bp100 - 1.21).abs() <= 0.03 && (dv100 - 1.28).abs() <= 0.03 { "matches" } else { "DIFFERS" });
    let r_band: Vec<f64> = [16u64, 32, 64, 100].iter().map(|g| sweep[g][3]).collect();
    println!("  gaps 16-100: Roaring {:?} B/edge (book ~2.0)", r_band.iter().map(|x| format!("{:.2}", x)).collect::<Vec<_>>());
    let r_dense: Vec<f64> = [1u64, 2, 4, 8].iter().map(|g| sweep[g][3]).collect();
    println!("  gaps 1-8:    Roaring {:?} B/edge (book 0.82 below a gap of ~10)", r_dense.iter().map(|x| format!("{:.2}", x)).collect::<Vec<_>>());
    let bp_never_larger = sweep.values().all(|r| r[2] <= r[1] + 1e-9);
    println!("  BlockPacked never larger than DeltaVarint at n=10,000: {} (book: true)", bp_never_larger);
    // Is the crossover near gap 64 a seed artefact? Check 10 seeds.
    let mut worst = (0u64, 0u64, f64::MIN);
    for seed in 1..=10u64 {
        let mut r = StdRng::seed_from_u64(seed);
        for &g in &[32u64, 48, 64, 80, 100] {
            let ids = users(&random_sorted(&mut r, n, g));
            let d = (encode(&ids, EncodingStrategy::BlockPacked).size_bytes() as f64
                - encode(&ids, EncodingStrategy::DeltaVarint).size_bytes() as f64) / n as f64;
            if d > worst.2 { worst = (seed, g, d); }
        }
    }
    println!("  max (BlockPacked - DeltaVarint) over seeds 1-10, gaps 32-100: {:+.3} B/edge (seed {}, gap {})",
             worst.2, worst.0, worst.1);
    println!("  Roaring above 8 B/edge (worse than SmallVec) from gap: {}",
             sweep.iter().find(|(_, r)| r[3] > 8.0).map(|(g, _)| g.to_string()).unwrap_or("none".into()));
    println!("  (book: above a mean gap of about 150,000; rows above 429,496 overflow 32 bits, see section 5)");

    // ------------------------------------------------------------------
    section("4. Time-ordered generated IDs vs dense ordinals (book: 5.0 and 4.5 B/edge)");
    // AOEE's IdGenerator: raw id = (seconds since 2020-01-01) << 16 | sequence.
    let mut rng = StdRng::seed_from_u64(7);
    let five_years = 5 * 365 * 86_400u64;
    let mut gen: Vec<u64> = (0..1000)
        .map(|_| (rng.gen_range(0..five_years) << 16) | rng.gen_range(0..4u64))
        .collect();
    gen.sort_unstable();
    gen.dedup();
    let gen_ids = users(&gen);
    let dv = encode(&gen_ids, EncodingStrategy::DeltaVarint).size_bytes() as f64 / gen.len() as f64;
    let bp = encode(&gen_ids, EncodingStrategy::BlockPacked).size_bytes() as f64 / gen.len() as f64;
    let mean_gap = (gen[gen.len() - 1] - gen[0]) as f64 / (gen.len() - 1) as f64;
    println!("1,000 friends who joined at random times over five years (IdGenerator layout), seed 7");
    println!("  mean gap {:.2e}; auto picks {}", mean_gap, name(EncodingStrategy::select(&gen_ids)));
    println!("  DeltaVarint {:.2} B/edge (book 5.0)  {}", dv, verdict(dv, 5.0, 0.1));
    println!("  BlockPacked {:.2} B/edge (book 4.5)  {}", bp, verdict(bp, 4.5, 0.1));
    let ord = users(&random_sorted(&mut rng, 1000, 1000));
    let dvo = encode(&ord, EncodingStrategy::DeltaVarint).size_bytes() as f64 / 1000.0;
    let bpo = encode(&ord, EncodingStrategy::BlockPacked).size_bytes() as f64 / 1000.0;
    println!("Same list size, IDs remapped to dense ordinals in a 1,000,000-user shard:");
    println!("  DeltaVarint {:.2} B/edge, BlockPacked {:.2} B/edge  (CAPACITY_PLANNING.md assumes ~1-2)", dvo, bpo);

    // ------------------------------------------------------------------
    section("5. Roaring and 64-bit IDs (book: IDs >= 2^32 come back wrong)");
    let posts: Vec<EntityId> = (1..=5000u64).map(|r| EntityId::new(EntityType::Post, r)).collect();
    let s = EncodingStrategy::select(&posts);
    let pl = PostingList::from_ids_compacted(&posts, 1);
    let back = pl.neighbors();
    println!("5,000 consecutive Post IDs (type 1 in bits 48-63): auto picks {}", name(s));
    println!("  first ID in : {:#018x}", posts[0].as_raw());
    println!("  first ID out: {:#018x}  (PostingList::from_ids_compacted -> neighbors())", back[0].as_raw());
    println!("  neighbors() == input: {}", back == posts);
    let gen_dense: Vec<EntityId> = users(&(0..5000u64).map(|i| (200_000_000u64 << 16) | i).collect::<Vec<_>>());
    let back2 = PostingList::from_ids_compacted(&gen_dense, 1).neighbors();
    println!("5,000 User IDs generated in one second by IdGenerator's layout: auto picks {}, neighbors() == input: {}",
             name(EncodingStrategy::select(&gen_dense)), back2 == gen_dense);
    let small: Vec<EntityId> = users(&(0..5000u64).collect::<Vec<_>>());
    println!("5,000 small sequential User IDs (what the tests use): neighbors() == input: {}",
             PostingList::from_ids_compacted(&small, 1).neighbors() == small);

    // ------------------------------------------------------------------
    section("6. Encodings a running shard actually produces (book section ch10-aoee-lsm)");
    let cfg = CompactionConfig::default();
    println!("CompactionConfig::default(): buffer_threshold {}, max_segments {}, segment_target_size {}",
             cfg.buffer_threshold, cfg.max_segments, cfg.segment_target_size);
    let mut rng = StdRng::seed_from_u64(7);
    let mut grown = PostingList::new();
    let mut all: Vec<u64> = random_sorted(&mut rng, 20_000, 50);
    // shuffle arrival order: edges arrive in time order, not ID order
    for i in (1..all.len()).rev() { let j = rng.gen_range(0..=i); all.swap(i, j); }
    for (t, &r) in all.iter().enumerate() {
        grown.add(EntityId::new(EntityType::User, r), t as u64 + 1);
        // Same rule as aoee-shard/src/shard.rs add_edge_with_metadata
        if grown.buffer_len() > cfg.buffer_threshold { grown.compact(&cfg); }
    }
    summarize("20,000 edges added one at a time (shard rule)", &grown);
    let mut loaded = PostingList::new();
    let mut sorted = all.clone(); sorted.sort_unstable();
    for (t, &r) in sorted.iter().enumerate() { loaded.add(EntityId::new(EntityType::User, r), t as u64 + 1); }
    loaded.compact(&cfg);
    summarize("same 20,000 edges loaded after a cache miss, one compaction", &loaded);
}

fn summarize(label: &str, pl: &PostingList) {
    let mut by: BTreeMap<&str, (usize, u64, usize, u32)> = BTreeMap::new();
    for seg in &pl.segments {
        let e = by.entry(name(seg.data.strategy())).or_insert((0, 0, 0, 0));
        e.0 += 1;
        e.1 += seg.count as u64;
        e.2 += seg.data.size_bytes();
        e.3 = e.3.max(seg.count);
    }
    println!("{}: {} segments, {} IDs in buffer", label, pl.segments.len(), pl.buffer_len());
    for (k, (segs, ids, bytes, maxc)) in by {
        println!("  {:<12} {:>4} segments, {:>6} IDs, largest {:>5} IDs, {:.2} B/edge", k, segs, ids, maxc, bytes as f64 / ids as f64);
    }
}
