# Hands-on step 2 (#7): Canada 30x30 conservation scenarios from Alejo et al. 2026.
# Score CAPTAIN's published plans and solve the same problems exactly in prioritizr.
#
# Usage: Rscript solve_prioritizr.R <zenodo dir> <out dir> [--time-limit=SECONDS]
#   <zenodo dir> holds the extracted record 10.5281/zenodo.17259008 (at least
#   cpInputsOutputs/conSc1..3 and puProcessing/pusGrid10X10kmDb.gpkg); see README.md.
#
# Per scenario, the problem is the one CAPTAIN was given (step4G-I scripts): planning
# units that hold at least one species, the scenario's cost layer, and a target of 10%
# of each species' range within those units (protection_target = 0.1). Plans:
#   captain             selection frequency over 10 replicates > paper's threshold
#                       (step4M_conservVisuals.R: 0.3, 0.3, 0.4)
#   prioritizr_minset   min cost s.t. every target met
#   prioritizr_matched  min cost s.t. every target met, same number of units as
#                       CAPTAIN's plan, and at least as many species occurrences
#   prioritizr_matched_notargets
#                       as matched but without targets: the cheapest plan with
#                       CAPTAIN's area and occurrences, i.e. CAPTAIN's own trade-off
# Gurobi at gap = 0 (ADR 0003).

suppressPackageStartupMessages({
  library(prioritizr)
  library(sf)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
pos <- args[!startsWith(args, "--")]
zdir <- pos[1]
out <- pos[2]
tl <- sub("^--time-limit=", "", args[startsWith(args, "--time-limit=")])
time_limit <- if (length(tl)) as.numeric(tl) else 3600
threads <- max(1L, parallel::detectCores() - 2L)
dir.create(out, showWarnings = FALSE, recursive = TRUE)

target <- 0.1
scenarios <- list(
  conSc1 = list(dir = "conSc1", pu = "pu_conSc1_V20.csv",
                puvsp = "puvsp_conSc1_V20.csv",
                priority = "pusPriorityConSc1_V20.csv", threshold = 0.3,
                captain_budget = 2210),
  conSc2 = list(dir = "conSc2", pu = "pu_conSc2_V20.csv",
                puvsp = "puvsp_conSc2_V20.csv",
                priority = "pusPriorityConSc2_V20.csv", threshold = 0.3,
                captain_budget = 1550),
  conSc3 = list(dir = "conSc3", pu = "pu_conSc3_V20.csv",
                puvsp = "puvsp_conSc3_V20.csv",
                priority = "pusPriorityconSc3_V20.csv", threshold = 0.4,
                captain_budget = 425)
)

# Co-benefit attributes reported in the paper (means over selected units).
grid <- st_drop_geometry(st_read(
  file.path(zdir, "puProcessing", "pusGrid10X10kmDb.gpkg"), quiet = TRUE))
cobenefits <- c("shi1992_2020", "totalCarbon2020", "irrecoverableCarbon2018",
                "waterOccurAbsChange", "canHumanFootprint", "threatSpeciesRichness")
grid <- grid[, c("PUID", cobenefits)]

score <- function(p, pu, sol, plan) {
  sel <- sol == 1
  tc <- eval_target_coverage_summary(p, data.frame(solution = sol))
  fr <- eval_feature_representation_summary(p, data.frame(solution = sol))
  g <- grid[match(pu$id[sel], grid$PUID), cobenefits]
  data.frame(
    plan = plan,
    n_units = sum(sel),
    cost = sum(pu$cost[sel]),
    species_at_target = sum(tc$met),
    n_species = nrow(tc),
    min_share_of_range = min(fr$relative_held),
    occurrences = sum(pu$occ[sel]),
    t(colMeans(g, na.rm = TRUE))
  )
}

solve_gurobi <- function(p) {
  p <- add_gurobi_solver(p, gap = 0, time_limit = time_limit, threads = threads,
                         verbose = FALSE)
  t0 <- Sys.time()
  sol <- solve(p, force = TRUE)
  list(sol = sol$solution_1,
       secs = as.numeric(difftime(Sys.time(), t0, units = "secs")),
       status = attr(sol, "status"), objective = attr(sol, "objective"))
}

all_scores <- list()
manifest_runs <- list()
for (sc in names(scenarios)) {
  cfg <- scenarios[[sc]]
  d <- file.path(zdir, "cpInputsOutputs", cfg$dir)
  pu_all <- read.csv(file.path(d, cfg$pu))[, c("id", "cost", "status")]
  rij <- read.csv(file.path(d, cfg$puvsp))
  prio <- read.csv(file.path(d, cfg$priority))

  # CAPTAIN's environment holds only units with at least one species.
  stopifnot(setequal(prio$PUID, unique(rij$pu)), all(pu_all$status == 0))
  pu <- pu_all[pu_all$id %in% rij$pu, ]
  pu$occ <- as.numeric(table(factor(rij$pu, levels = pu$id)))
  pu$one <- 1
  spp <- data.frame(id = sort(unique(rij$sp)))
  spp$name <- paste0("sp", spp$id)
  rij <- data.frame(pu = rij$pu, species = rij$sp, amount = rij$amount)

  base <- problem(pu, spp, rij, cost_column = "cost") |>
    add_min_set_objective() |>
    add_relative_targets(target) |>
    add_binary_decisions()

  captain <- as.numeric(prio$Priority[match(pu$id, prio$PUID)] > cfg$threshold)
  cap_score <- score(base, pu, captain, "captain")

  minset <- solve_gurobi(base)
  match_captain <- function(p) {
    p |>
      add_linear_constraints(threshold = cap_score$n_units, sense = "=", data = "one") |>
      add_linear_constraints(threshold = cap_score$occurrences, sense = ">=",
                             data = "occ")
  }
  matched <- solve_gurobi(match_captain(base))
  notargets <- solve_gurobi(match_captain(add_absolute_targets(base, 0)))

  sc_scores <- rbind(
    cap_score,
    score(base, pu, minset$sol, "prioritizr_minset"),
    score(base, pu, matched$sol, "prioritizr_matched"),
    score(base, pu, notargets$sol, "prioritizr_matched_notargets")
  )
  sc_scores$seconds <- c(NA, minset$secs, matched$secs, notargets$secs)
  jaccard <- function(a) sum(a == 1 & captain == 1) / sum(a == 1 | captain == 1)
  sc_scores$overlap_with_captain <- c(1, jaccard(minset$sol), jaccard(matched$sol),
                                      jaccard(notargets$sol))
  all_scores[[sc]] <- cbind(scenario = sc, sc_scores)

  # Per-species shares stay in local-data (IUCN/BirdLife derivatives; see
  # docs/design/05_data_licences.md).
  per_sp <- function(sol, plan) {
    fr <- eval_feature_representation_summary(base, data.frame(solution = sol))
    data.frame(plan = plan, species = fr$feature, range_units = fr$total_amount,
               share = fr$relative_held)
  }
  write.csv(rbind(per_sp(captain, "captain"),
                  per_sp(minset$sol, "prioritizr_minset"),
                  per_sp(matched$sol, "prioritizr_matched"),
                  per_sp(notargets$sol, "prioritizr_matched_notargets")),
            file.path(out, paste0("species_", sc, ".csv")), row.names = FALSE)
  write.csv(data.frame(PUID = pu$id, captain_priority = prio$Priority[match(pu$id, prio$PUID)],
                       captain = captain, prioritizr_minset = minset$sol,
                       prioritizr_matched = matched$sol,
                       prioritizr_matched_notargets = notargets$sol),
            file.path(out, paste0("plans_", sc, ".csv")), row.names = FALSE)

  manifest_runs[[sc]] <- list(
    n_units = nrow(pu), n_species = nrow(spp), captain_threshold = cfg$threshold,
    captain_cost_budget_per_replicate = cfg$captain_budget,
    minset = minset[c("status", "objective", "secs")],
    matched = matched[c("status", "objective", "secs")],
    matched_notargets = notargets[c("status", "objective", "secs")]
  )
}

scores <- do.call(rbind, all_scores)
write.csv(scores, file.path(out, "scores.csv"), row.names = FALSE)
print(scores, digits = 4, row.names = FALSE)

manifest <- list(
  script = "analyses/02-canada-30x30/solve_prioritizr.R",
  data = "Alejo et al. 2026, Zenodo 10.5281/zenodo.17259008 (V20 files)",
  date = format(Sys.time(), "%Y-%m-%dT%H:%M:%S%z"),
  r = R.version.string,
  packages = sapply(c("prioritizr", "gurobi", "sf"), function(p) {
    tryCatch(as.character(packageVersion(p)), error = function(e) NA)
  }),
  formulation = list(
    minset = "min set, relative targets 0.1, binary, cost = scenario cost",
    matched = "minset + sum x = n(captain) + sum occ x >= occ(captain)",
    matched_notargets = "matched with absolute targets 0"
  ),
  solver_settings = list(solver = "gurobi", gap = 0, time_limit = time_limit,
                         threads = threads),
  runs = manifest_runs
)
write_json(manifest, file.path(out, "manifest.json"), auto_unbox = TRUE,
           pretty = TRUE, digits = NA)
capture.output(sessionInfo(), file = file.path(out, "sessionInfo.txt"))
