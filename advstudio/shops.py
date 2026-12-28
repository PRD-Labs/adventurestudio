"""
Shops.  A shop is set up in the studio's shop editor (what it sells and for how much, whether it
buys things back) and used in any event with one line:

    shop Brom's Smithy

When the adventure is compiled that line becomes an ordinary event script (shown by the editor's
"Show the script" button): the wares are listed in the text window, numbered, a page at a time,
and the party buys with the number keys, turns the page with M, sells with S, leaves with L.
"""
import re

PER_PAGE = 7
SHOP_KEYS = ("name", "title", "greeting", "farewell", "picture", "items", "buys", "sell_percent")


MAX_SHOPS = 15


def new_shop(name):
    return {"name": name, "title": name.upper(), "greeting": "Welcome! What will it be?",
            "farewell": "Come again!", "picture": "", "items": [], "buys": True, "sell_percent": 50,
            "cash_d": 2 * 240, "notes": True, "dishonest": 0, "spot": 100}


def price_of(ware, item):
    """A ware's price in pence (shops made before money was in pounds, shillings and pence
    kept prices in 'gold': one gold piece is taken as a shilling)."""
    if "price_d" in ware:
        return int(ware["price_d"])
    if "price" in ware:
        return int(ware["price"]) * 12
    return value_of(item)


def value_of(item):
    if "value_d" in item:
        return int(item["value_d"])
    return int(item.get("value", 1)) * 12


def _q(s):
    return (s or "").replace('"', "'")


def _line(n, name, price, width=37):
    from .money import short
    left = "%d %s" % (n, name.upper())
    right = short(price)
    dots = max(1, width - len(left) - len(right))
    return left + "." * dots + right


def _pages(rows, room):
    return [rows[i:i + room] for i in range(0, len(rows), room)] or [[]]


def shop_script(shop, items, number=0):
    """The event script of a shop (shop number `number`: its till).  items: {name (lower case): item}."""
    wares = []
    for w in shop.get("items", []):
        it = items.get(w.get("item", "").lower())
        if not it:
            raise KeyError("the shop sells %r, which isn't an item" % w.get("item"))
        wares.append((it["name"], max(0, min(65535, price_of(w, it)))))
    buys = bool(shop.get("buys")) and wares
    pct = max(0, min(100, int(shop.get("sell_percent", 50))))
    title = _q(shop.get("title") or shop["name"].upper())
    out = []
    emit = out.append
    if shop.get("picture"):
        emit("picture %s" % shop["picture"])
    if shop.get("greeting"):
        emit('say "%s"' % _q(shop["greeting"]))
        emit("pause")
    # what is shown and chosen, page by page
    buy_pages = _pages(wares, PER_PAGE - (1 if buys else 0))
    # what the shopkeeper says after a sale (one copy, called from every ware)
    # (the party picks wares into a basket and pays for them all at once: a bigger sum, so
    # bigger coins and notes come out of the purse)
    emit("sub picked")
    emit("    if result 1")
    emit("        counter shop basket + 1")
    emit('        say "IN YOUR BASKET. PAY AS YOU LEAVE."')
    emit("    end")
    emit("    if result 3")
    emit('        say "NOBODY HAS ROOM TO CARRY IT."')
    emit("    end")
    emit("    if result 4")
    emit('        say "YOUR BASKET IS FULL. PAY FOR IT FIRST."')
    emit("    end")
    emit("    pause")
    emit("end")
    emit("sub leave")                                  # (they pay on the way out)
    emit("    counter shop stay = 0")
    emit("    if counter shop basket > 0")
    emit("        basket buy")
    emit("        counter shop basket = 0")
    emit("        if result 1")
    emit('            say "SOLD TO YOU."')
    emit("        else")
    emit('            say "THEN IT ALL GOES BACK ON THE SHELF."')
    emit("            counter shop stay = 1")
    emit("        end")
    emit("        pause")
    emit("    end")
    emit("end")
    if buys:
        emit("sub sold")
        emit("    if result 1")
        emit('        say "BOUGHT FROM YOU."')
        emit("    end")
        emit("    if result 0")
        emit('        say "YOU HAVEN\'T GOT ONE."')
        emit("    end")
        emit("    if result 2")
        emit('        say "I HAVEN\'T THE MONEY FOR THAT."')
        emit("    end")
        emit("    if result 3")
        emit('        say "SUIT YOURSELF. KEEP IT, THEN."')
        emit("    end")
        emit("    pause")
        emit("end")
    for k, rows in enumerate(buy_pages):
        if rows:
            emit("sub list %d" % (k + 1))
            emit('    say "%s"' % "\\n".join(_q(_line(i + 1, nm, pr)) for i, (nm, pr) in enumerate(rows)))
            emit("end")
    emit("till %d" % number)
    emit("counter shop page = 1")
    emit("counter shop selling = 0")
    emit("counter shop basket = 0")
    emit("basket empty")
    emit("while gold >= 0")

    if buys:                                          # (Sell / Buy: one copy)
        emit("sub swap")
        emit("    if counter shop selling = 0")
        emit("        counter shop selling = 1")
        emit("    else")
        emit("        counter shop selling = 0")
        emit("    end")
        emit("    counter shop page = 1")
        emit("end")
    from .money import fmt

    def page(k, rows, n_pages):
        """One page of wares: bought from it (into the basket) or, if the shop buys, sold to it."""
        ind = "        "
        emit("    if counter shop page = %d" % (k + 1))
        emit(ind + "clear")
        suffix = "  (%d/%d)" % (k + 1, n_pages) if n_pages > 1 else ""
        opts = ['"%d"' % (i + 1) for i in range(len(rows))]
        tail = (['"More"'] if n_pages > 1 else []) + ['"Leave"']
        if buys:
            emit(ind + "if counter shop selling = 0")
            emit(ind + '    say "%s"' % _q(title + suffix))
            emit(ind + "else")
            emit(ind + '    say "%s"' % _q(title + " - WE BUY AT %d%%" % pct + suffix))
            emit(ind + "end")
        else:
            emit(ind + 'say "%s"' % _q(title + suffix))
        if rows:
            emit(ind + "call list %d" % (k + 1))
        else:
            emit(ind + 'say "NOTHING FOR SALE TODAY."')
        emit(ind + "choose " + " ".join(opts + (['"Buy/Sell"'] if buys else []) + tail))
        for i, (nm, pr) in enumerate(rows):
            emit(ind + "if choice %d" % (i + 1))
            if buys:
                emit(ind + "    if counter shop selling = 0")
                emit(ind + "        basket add %s for %s" % (nm, fmt(pr)))
                emit(ind + "        call picked")
                emit(ind + "    else")
                emit(ind + "        trade sell %s for %s" % (nm, fmt(pr * pct // 100)))
                emit(ind + "        call sold")
                emit(ind + "    end")
            else:
                emit(ind + "    basket add %s for %s" % (nm, fmt(pr)))
                emit(ind + "    call picked")
            emit(ind + "end")
        extra = (["Swap"] if buys else []) + (["More"] if n_pages > 1 else []) + ["Leave"]
        for j, e in enumerate(extra):
            emit(ind + "if choice %d" % (len(rows) + j + 1))
            if e == "Leave":
                emit(ind + "    call leave")
                emit(ind + "    if counter shop stay = 0")
                emit(ind + "        break")
                emit(ind + "    end")
            elif e == "More":
                emit(ind + "    counter shop page = %d" % (1 if k + 1 >= n_pages else k + 2))
                emit(ind + "    next")
            else:
                emit(ind + "    call swap")
                emit(ind + "    next")
            emit(ind + "end")
        emit("    end")
    for k, rows in enumerate(buy_pages):
        page(k, rows, len(buy_pages))
    emit("end")
    emit("clear")
    if shop.get("farewell"):
        emit('say "%s"' % _q(shop["farewell"]))
    if shop.get("picture"):
        emit("pause")
        emit("picture off")
    return "\n".join(out)
