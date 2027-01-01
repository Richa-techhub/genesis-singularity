use std::{collections::HashSet, fs, process};
struct Order<'a> { id: &'a str, side: &'a str, price: i32, qty: i32 }
fn main() {
    let data = fs::read_to_string("orders.txt").unwrap_or_else(|_| {
        eprintln!("Missing orders.txt");
        process::exit(1);
    });
    let mut book: Vec<Order> = Vec::new();
    let mut seen = HashSet::new();
    for row in data.lines().filter(|s| !s.trim().is_empty()) {
        let x: Vec<_> = row.split_whitespace().collect();
        let (kind, id) = (x[0], x[1]);
        if kind == "X" {
            if let Some(j) = book.iter().position(|o| o.id == id) {
                println!("CANCEL {id} {}", book.remove(j).qty);
            } else { println!("REJECT {id}"); }
            continue;
        }
        if !seen.insert(id) {
            println!("REJECT {id}");
            continue;
        }
        let side = x[2];
        let price: i32 = x[3].parse().unwrap();
        let mut left: i32 = x[4].parse().unwrap();
        let sign = if side == "B" { 1 } else { -1 };
        while left > 0 {
            // First minimum wins ties. Deletion preserves order.
            let best = book.iter().enumerate()
                .filter(|(_,o)| o.side != side)
                .min_by_key(|(_,o)| sign * o.price);
            let Some((j, order)) = best else { break };
            let p = order.price;
            if kind == "L" && sign*p > sign*price { break; }
            let size = left.min(order.qty);
            println!("FILL {id} {} {p} {size}", order.id);
            left -= size;
            book[j].qty -= size;
            if book[j].qty == 0 { book.remove(j); }
        }
        if left > 0 && kind == "L" {
            book.push(Order { id, side, price, qty: left });
            println!("REST {id} {price} {left}");
        } else if left > 0 { println!("EXPIRE {id} {left}"); }
    }
    for o in book {
        println!("OPEN {} {} {} {}", o.id, o.side, o.price, o.qty);
    }
}
