# Rebuild CAPTAIN v3's static toy problem in prioritizr, solve it exactly, and score
# every plan (CAPTAIN, greedy, random, Python MILP, prioritizr) with prioritizr's
# eval_*_summary() functions.
#
# Usage: Rscript solve_prioritizr.R <dir written by export_problem.py> [--highs]
#        [--time-limit=SECONDS]
# Gurobi is the solver (ADR 0003); --highs adds a HiGHS solve as an optional
# open-source check.
#
# Mapping (see README.md): CAPTAIN maximises
#   R(x) = 1 - sum_s w_s y_s / sum_s w_s - c.x / C,   y_s = relative shortfall of s,
# with exactly n cells. Minimising sum_s w_s y_s + (sum_s w_s / C) c.x is the same
# problem, which is prioritizr's minimum shortfall objective with feature weights w_s,
# relative targets t, planning-unit cost 1 and budget n, plus a linear penalty
# (sum_s w_s / C) on CAPTAIN's cost layer, plus an equality constraint sum x = n.
# Then R(x) = 1 - objective / sum_s w_s.

suppressPackageStartupMessages({
  library(prioritizr)
  library(terra)
  library(jsonlite)
})

args <- commandArgs(trailingOnly = TRUE)
dir <- args[!startsWith(args, "--")][1]
use_highs <- "--highs" %in% args
tl <- sub("^--time-limit=", "", args[startsWith(args, "--time-limit=")])
time_limit <- if (length(tl)) as.numeric(tl) else 3600
threads <- max(1L, parallel::detectCores() - 2L)

pu <- rast(file.path(dir, "pu.tif"))
cost <- rast(file.path(dir, "cost.tif"))
features <- rast(file.path(dir, "features.tif"))
spp <- read.csv(file.path(dir, "species.csv"))
py <- read.csv(file.path(dir, "scores_python.csv"))
stopifnot(nlyr(features) == nrow(spp), all(names(features) == spp$species))

target <- 0.1
n_cells <- py$n_cells[py$plan == "captain40"]
w <- spp$weight
C <- global(cost, "sum", na.rm = TRUE)[[1]]
penalty <- sum(w) / C

base <- problem(pu, features) |>
  add_min_shortfall_objective(budget = n_cells) |>
  add_relative_targets(target) |>
  add_feature_weights(w) |>
  add_linear_penalties(penalty = penalty, data = cost) |>
  add_linear_constraints(threshold = n_cells, sense = "=", data = pu) |>
  add_binary_decisions()

# CAPTAIN's reward for a plan, computed from prioritizr's own evaluation functions.
score <- function(p, sol) {
  tc <- eval_target_coverage_summary(p, sol)
  fr <- eval_feature_representation_summary(p, sol)
  stopifnot(identical(tc$feature, spp$species))
  # Shortfall as a fraction of the target (prioritizr's relative_shortfall is a
  # fraction of the total amount instead).
  y <- tc$absolute_shortfall / tc$absolute_target
  pop <- 1 - sum(w * y) / sum(w)
  cost_share <- global(sol * cost, "sum", na.rm = TRUE)[[1]] / C
  data.frame(
    n_cells = eval_n_summary(p, sol)$n,
    reward = pop - cost_share,
    pop_term = pop,
    cost_share = cost_share,
    species_at_target = sum(tc$met),
    min_share = min(fr$relative_held)
  )
}

solve_with <- function(solver_name) {
  p <- switch(solver_name,
    highs = add_highs_solver(base, gap = 0, time_limit = time_limit,
                             threads = threads, verbose = FALSE),
    gurobi = add_gurobi_solver(base, gap = 0, time_limit = time_limit,
                               threads = threads, verbose = FALSE)
  )
  t0 <- Sys.time()
  sol <- solve(p, force = TRUE)
  secs <- as.numeric(difftime(Sys.time(), t0, units = "secs"))
  writeRaster(sol, file.path(dir, paste0("plan_prioritizr_", solver_name, ".tif")),
              overwrite = TRUE, datatype = "FLT8S")
  list(sol = sol, secs = secs, objective = attr(sol, "objective"),
       status = attr(sol, "status"), runtime = attr(sol, "runtime"))
}

solvers <- c("gurobi", if (use_highs) "highs")
runs <- setNames(lapply(solvers, solve_with), solvers)

# --- Score all plans --------------------------------------------------------------
plan_files <- c(
  setNames(file.path(dir, paste0("plan_", py$plan, ".tif")), py$plan),
  setNames(file.path(dir, paste0("plan_prioritizr_", solvers, ".tif")),
           paste0("prioritizr_", solvers))
)
scores <- do.call(rbind, lapply(names(plan_files), function(nm) {
  cbind(plan = nm, score(base, rast(plan_files[[nm]])))
}))
scores$seconds <- NA_real_
for (s in solvers) scores$seconds[scores$plan == paste0("prioritizr_", s)] <- runs[[s]]$secs
write.csv(scores, file.path(dir, "scores_prioritizr.csv"), row.names = FALSE)

# --- Cross-tool checks ------------------------------------------------------------
both <- merge(py, scores, by = "plan", suffixes = c("_py", "_r"))
both$reward_diff <- both$reward_r - both$reward_py
checks <- list(
  max_abs_reward_diff_python_vs_prioritizr = max(abs(both$reward_diff)),
  objective_to_reward = lapply(runs, function(r) 1 - r$objective / sum(w))
)

print(scores, digits = 6, row.names = FALSE)
cat("\nPython vs prioritizr scoring of the same plans (reward difference):\n")
print(both[, c("plan", "reward_py", "reward_r", "reward_diff")], digits = 10,
      row.names = FALSE)
cat("\nSolver runs:\n")
for (s in solvers) {
  cat(sprintf("  %-7s status=%s objective=%.10f reward(from objective)=%.10f %.1fs\n",
              s, runs[[s]]$status, runs[[s]]$objective,
              1 - runs[[s]]$objective / sum(w), runs[[s]]$secs))
}

manifest <- list(
  script = "analyses/01-static-toy/solve_prioritizr.R",
  date = format(Sys.time(), "%Y-%m-%dT%H:%M:%S%z"),
  r = R.version.string,
  packages = sapply(c("prioritizr", "highs", "gurobi", "terra"), function(p) {
    tryCatch(as.character(packageVersion(p)), error = function(e) NA)
  }),
  formulation = list(
    objective = "min shortfall, budget = n cells (pu cost 1)",
    targets = "relative 0.1", weights = w, linear_penalty = penalty,
    linear_constraint = paste("sum x =", n_cells), decisions = "binary"
  ),
  solver_settings = list(gap = 0, time_limit = time_limit, threads = threads),
  runs = lapply(runs, function(r) r[c("status", "objective", "runtime", "secs")]),
  checks = checks
)
write_json(manifest, file.path(dir, "manifest_prioritizr.json"),
           auto_unbox = TRUE, pretty = TRUE, digits = NA)
capture.output(sessionInfo(), file = file.path(dir, "sessionInfo_prioritizr.txt"))
