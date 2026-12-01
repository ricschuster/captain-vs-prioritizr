# Solve one rolling-horizon decision of the dynamic test with prioritizr.
#
# Usage: Rscript solve_step.R <step dir>
#
# The step dir is written by policies.StepSolver and holds:
#   step.json     mode ("rep" or "loss"), n_select, weights, and for "rep"
#                 target and penalty; solver settings gap, time_limit, threads
#   pu.tif        1 on CAPTAIN's valid cells, NA elsewhere
#   features.tif  one band per species (current populations for "rep",
#                 carrying capacity saved for "loss")
#   locked.tif    1 = already protected, 0 = not
#   cost.tif      cost per cell, current or horizon mean ("rep", and "loss"
#                 with a penalty)
# It writes plan.tif (1 = selected, 0 = not) and solve.json.
#
# Formulations (docs/design/06_dynamic_test.md, "Policies"):
#   rep:  min shortfall, relative targets, feature weights, planning-unit
#         cost 1 with budget n_select, linear penalty on the cost,
#         sum x = n_select, protected cells locked in (step 1's mapping,
#         analyses/01-static-toy/solve_prioritizr.R).
#   loss: max utility, feature weights, budget n_select, sum x = n_select,
#         protected cells locked out, and a linear penalty on the cost when
#         step.json has one (prioritizr subtracts it for max objectives).
# Gurobi, gap 0 (ADR 0003).

suppressPackageStartupMessages({
  library(prioritizr)
  library(terra)
  library(jsonlite)
})

dir <- commandArgs(trailingOnly = TRUE)[1]
spec <- fromJSON(file.path(dir, "step.json"))
threads <- if (is.null(spec$threads)) max(1L, parallel::detectCores() - 2L) else spec$threads

pu <- rast(file.path(dir, "pu.tif"))
features <- rast(file.path(dir, "features.tif"))
locked <- rast(file.path(dir, "locked.tif"))
n_locked <- global(locked, "sum", na.rm = TRUE)[[1]]
stopifnot(nlyr(features) == length(spec$weights))
names(features) <- paste0("f", seq_len(nlyr(features)))

t0 <- Sys.time()
if (spec$mode == "rep") {
  cost <- rast(file.path(dir, "cost.tif"))
  p <- problem(pu, features) |>
    add_min_shortfall_objective(budget = spec$n_select) |>
    add_relative_targets(spec$target) |>
    add_feature_weights(spec$weights) |>
    add_linear_penalties(penalty = spec$penalty, data = cost) |>
    add_linear_constraints(threshold = spec$n_select, sense = "=", data = pu)
  if (n_locked > 0) p <- add_locked_in_constraints(p, locked)
} else if (spec$mode == "loss") {
  p <- problem(pu, features) |>
    add_max_utility_objective(budget = spec$n_select) |>
    add_feature_weights(spec$weights) |>
    add_linear_constraints(threshold = spec$n_select, sense = "=", data = pu)
  if (!is.null(spec$penalty)) {
    p <- add_linear_penalties(p, penalty = spec$penalty,
                              data = rast(file.path(dir, "cost.tif")))
  }
  if (n_locked > 0) p <- add_locked_out_constraints(p, locked)
} else {
  stop("unknown mode: ", spec$mode)
}
p <- p |>
  add_binary_decisions() |>
  add_gurobi_solver(gap = spec$gap, time_limit = spec$time_limit,
                    threads = threads, verbose = FALSE)
build_s <- as.numeric(difftime(Sys.time(), t0, units = "secs"))

sol <- solve(p, force = TRUE)
total_s <- as.numeric(difftime(Sys.time(), t0, units = "secs"))
writeRaster(sol, file.path(dir, "plan.tif"), overwrite = TRUE, datatype = "INT1U",
            NAflag = 255)

gap <- attr(sol, "gap")
log <- list(
  mode = spec$mode,
  status = attr(sol, "status"),
  objective = attr(sol, "objective"),
  gap = if (is.null(gap)) NA else gap,
  solver_runtime_s = attr(sol, "runtime"),
  build_s = build_s,
  r_total_s = total_s,
  n_selected = global(sol, "sum", na.rm = TRUE)[[1]],
  n_locked = n_locked,
  time_limit = spec$time_limit,
  threads = threads,
  prioritizr = as.character(packageVersion("prioritizr")),
  gurobi = as.character(packageVersion("gurobi"))
)
write_json(log, file.path(dir, "solve.json"), auto_unbox = TRUE, pretty = TRUE,
           digits = NA)
