emit <- function(...) cat(trimws(paste(...)), "\n", sep="")
# Rows stay in arrival order, including after a partial fill.
book <- data.frame(id=character(), side=character(),
                   price=integer(), qty=integer())
seen <- character()
for (line in readLines("orders.txt")) {
  if (!nzchar(trimws(line))) next
  x <- strsplit(trimws(line), "[[:space:]]+")[[1]]
  kind <- x[1]
  id <- x[2]
  if (kind == "X") {
    j <- match(id, book$id)
    if (is.na(j)) {
      emit("REJECT", id, "\n")
    } else {
      emit("CANCEL", id, book$qty[j], "\n")
      book <- book[-j, ]
    }
    next
  }
  if (id %in% seen) {
    emit("REJECT", id, "\n")
    next
  }
  seen <- c(seen, id)
  side <- x[3]
  price <- as.integer(x[4])
  left <- as.integer(x[5])
  while (left > 0) {
    opp <- which(book$side != side)
    if (!length(opp)) break
    direction <- if (side == "B") 1 else -1
    j <- opp[which.min(direction * book$price[opp])]
    p <- book$price[j]
    if (kind == "L" && direction*p > direction*price) break
    size <- min(left, book$qty[j])
    emit("FILL", id, book$id[j], p, size, "\n")
    left <- left - size
    book$qty[j] <- book$qty[j] - size
    if (book$qty[j] == 0) book <- book[-j, ]
  }
  if (left > 0 && kind == "L") {
    book <- rbind(book, data.frame(id=id, side=side,
                                    price=price, qty=left))
    emit("REST", id, price, left, "\n")
  } else if (left > 0) emit("EXPIRE", id, left, "\n")
}
for (i in seq_len(nrow(book))) {
  emit("OPEN", book$id[i], book$side[i],
      book$price[i], book$qty[i], "\n")
}
