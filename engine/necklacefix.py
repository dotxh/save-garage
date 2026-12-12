# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""Experimental story fixes "Yasmani missing amethyst necklace", "Yasmani missing diamond ring" and "Yasmani missing buffalo
skull chain": give a character back a jewelry piece from a store's safe when the save has that safe emptied and no such
piece in the pockets (Save Garage feature module, shown as fixes in the Completion tab's Story fixes, next to "Raul won't
call Lucia"; storyfixes.py lists them and applies them). Story mode only. (The module keeps the name of the first fix, the
necklace.)

THE PROBLEM
  Yasmani's Jewelry Jobs (Chapter 3) wants one piece from the safe of each of three stores: the Buffalo Skull Chain
  (Casa de Empeno), the Diamond Ring (Richardson Jewelry & Diamonds) and the Amethyst Necklace (Donovan Banks & Co.). The
  pieces are carried, and per the guides a piece is lost if the character dies or is arrested before it is sold, even
  from the trunk. The safe is not refilled, so a save that lost a piece can never finish the job, and the story can stall
  behind it. This puts one piece back in the pocket; the player then sells it to Yasmani as usual.

WHAT THE GAME WRITES (from one PS5 playthrough's saves; nothing here is copied from a save)
  The necklace: two game-written saves a few minutes apart, one right before Donovan Banks & Co. was robbed and one right
  after the necklace was taken and the police lost, differ in the inventory section (d3f59a5e) by exactly one new row in
  Lucia's main list (inventory 0, list 1), besides an ammo count: ItemIds 0x2CFAB88F, Quantities 1, EquippedFlags false,
  SlotIds slotid_pocket (0xDFB35A06), parent the character's own `character` row (list 5, the same parent as her
  cigarettes and painkillers), registered in Items as (row << 4) | 1. The StolenItem and LootedMask records didn't change
  either, so the piece is carried as an ordinary inventory item. The robbery history and ambient objectives did change (a
  new store record, an objective step), and this fix leaves them as they are.
  The ring and the chain: two more saves, each taken right after one of those thefts, from the same starting point
  (same console GUIDs). Their Lucia inventories differ from each other by exactly one pocket row each, same shape as the
  necklace row (quantity 1, slotid_pocket, parent her character row): the ring save holds 0xD8FA9DB4, the chain save holds
  0xC1B6E209, and neither is in the other save, in the save from before the necklace theft or in the later one that lost
  the necklace. Each save's Discovery FlagState has its own store at 0x80000 (hit) and no other jewelry store: Richardson
  Jewelry & Diamonds (0x6A9EF610) in the ring save, Casa de Empeno (0x76EC4459) in the chain save (the store names are
  gamelabels.py's). The item ids have no known internal name or game text, so that they are the pieces is inferred: each
  is the only inventory difference between the saves, and it goes with that store's robbery.
  A save from later in the story, with the necklace lost, has all three stores in the Discovery FlagState with the safe
  bit set (Donovan Banks & Co. 0x80400, the other two 0x80600); the one with the necklace carried, taken minutes after the
  theft, had 0x80000 only.

WHEN EACH IS OFFERED (read()'s 'state', per piece)
  * 'missing': the store's FlagState has the safe bit (0x400) and neither character holds the item anywhere in the
    inventory. The only state the fix is applied in.
  * 'has_item': a character holds the item (carried, or still to sell). Nothing to do; applying changes nothing.
  * 'not_taken': the store's safe isn't marked taken, so the piece may still be in the safe: rob the store instead.
  * 'unknown': the inventory or the Discovery list can't be read as Save Garage expects.
  The save does not say whether a piece was already sold, so a save that sold it legitimately also reads 'missing'. The
  page says so, and each fix is a switch the player turns on, one per piece.

WHAT IT WRITES (the inventory section only)
  One main-list row like the one above per piece switched on, for Lucia (inventory 0, where the game put them in the saves
  we have; Jason's inventory is only read, to see whether he holds it): a GUID of the console's (the high 32 bits of
  sp_player, counting up from the highest of that console's GUIDs), the parent index of her `character` row, Quantities 1,
  EquippedFlags false, and the Items entry. It is appended column by column in the section's own text, as consumables.py
  and items.py do, never re-serialised. The read-back checks, for each piece, that the inventory is exactly the old one plus
  that one row (items._verify), that every other inventory and the rest of the section are unchanged, and that the row is
  there once. The item limit is respected as for any added item. Several pieces are added one after the other, each read
  back before the next.

RISK: experimental. The rows have the shape of every game-written pocket row and of the ones the game wrote for these
pieces, but nothing here has been loaded on a console, and the item ids are inferred (see above), not read from the
game's text. Keep a copy of the save without the fix.
"""
import collections

import featurelib as fl
import consumables
import guns
import items
import money
import robberies

FEATURE = 'storyFixes'
SEC = money.SEC_INV
POCKET = money.joaat('slotid_pocket')
WHO = 'lucia'                                          # whose inventory gets it
NTH, NAME_OF = guns.NTH, guns.NAME

# key, fix name, the item that appeared in the pocket when the piece was taken, the store (a Discovery FlagState Name; see
# robberies.LOCATIONS) whose safe it came from, and the piece's and the store's names for messages
Piece = collections.namedtuple('Piece', 'key name item store piece shop')
PIECES = (
    Piece('yasmaniNecklace', 'Yasmani missing amethyst necklace', 0x2cfab88f, 0xcbac4a98, 'amethyst necklace', 'Donovan Banks & Co.'),
    Piece('yasmaniRing', 'Yasmani missing diamond ring', 0xd8fa9db4, 0x6a9ef610, 'diamond ring', 'Richardson Jewelry & Diamonds'),
    Piece('yasmaniChain', 'Yasmani missing buffalo skull chain', 0xc1b6e209, 0x76ec4459, 'buffalo skull chain', 'Casa de Empeno'),
)
BY_KEY = {p.key: p for p in PIECES}
KEYS = tuple(p.key for p in PIECES)
KEY, NAME, NECKLACE, DONOVAN = PIECES[0].key, PIECES[0].name, PIECES[0].item, PIECES[0].store   # the first fix


def _look(b):
    """(save, inventory text, section top, inventories, {who: view}, {store: FlagState value}). Raises FeatureError /
    ValueError / KeyError / IndexError / TypeError on a layout Save Garage doesn't know."""
    s = fl.Save(b)
    t = s.text(SEC)
    top, invs = guns._inventories(t)
    views = {who: guns._view(invs[nth], who) for who, nth in NTH.items()}
    _, _, fs = robberies._flagstate(s.text(robberies.SEC_DISC))
    return s, t, top, invs, views, {k: v[2] for k, v in fs.items()}


def _holds(views, piece):
    return [who for who, v in views.items() if any(r['item'] == piece.item for r in v['rows'])]


def _state(views, flags, piece):
    """flags: {store: FlagState value}."""
    if _holds(views, piece):
        return 'has_item'
    f = flags.get(piece.store)
    if f is None or not f & robberies.SAFE:
        return 'not_taken'
    return 'missing'


def _entry(piece, state, flags, carried):
    f = flags.get(piece.store) if flags else None
    return {'key': piece.key, 'name': piece.name, 'state': state, 'canFix': state == 'missing', 'status': 'experimental',
            'item': fl.hexid(piece.item), 'safeTaken': None if f is None else bool(f & robberies.SAFE),
            'carriedBy': carried, 'character': WHO}


def read_fixes(b):
    """The fixes as storyfixes.read() lists them, one per piece (same keys as its flow fixes where they apply): 'key',
    'name', 'state' (see WHEN EACH IS OFFERED), 'canFix', 'status' ('experimental'), plus 'item' (the item id),
    'safeTaken' (the store's safe bit, None where the store has no FlagState), 'carriedBy' (the characters that hold the
    item) and 'character' (who would get it). State 'unknown' for every piece where the sections can't be read."""
    try:
        _, _, _, _, views, flags = _look(b)
    except (fl.FeatureError, fl.money.SaveError, ValueError, KeyError, IndexError, TypeError):
        return [_entry(p, 'unknown', None, []) for p in PIECES]
    return [_entry(p, _state(views, flags, p), flags, _holds(views, p)) for p in PIECES]


def read_fix(b, key=KEY):
    """One of read_fixes(), by key (the necklace's by default)."""
    return [x for x in read_fixes(b) if x['key'] == key][0]


class _NewRows:
    """The one row, in the form items._layout takes: a main-list pocket row under the character's own row."""

    def __init__(self, view, item):
        self.rows = [{'list': 1, 'item': item, 'slot': POCKET, 'parent': ('old', view['root']), 'qty': 1, 'eq': False,
                      'extra': {}}]


def _apply_one(b, piece):
    try:
        s, t, top, invs, views, flags = _look(b)
    except (fl.FeatureError, fl.money.SaveError, ValueError, KeyError, IndexError, TypeError) as e:
        raise fl.FeatureError('necklace_layout') from e
    state = _state(views, flags, piece)
    if state == 'has_item':
        return b, []
    if state != 'missing':
        raise fl.FeatureError('fix_not_applicable', detail=state)
    nth = NTH[WHO]
    view = views[WHO]
    n = len(view['items'])
    if money.item_over(n, 1, consumables.ITEM_MAX, consumables.ITEM_HEADROOM, WHO):
        raise fl.FeatureError('item_limit', money.item_detail(WHO, n, 1, consumables.ITEM_MAX, consumables.ITEM_HEADROOM))
    next_guid = consumables._guids(invs)
    try:
        values, new_parents, new_items, _ = items._layout(_NewRows(view, piece.item), invs[nth], next_guid)
        t2 = items._edit(t, nth, invs[nth], values, new_parents, new_items, [])
    except fl.FeatureError as e:
        raise fl.FeatureError('necklace_layout' if str(e) == 'items_layout' else str(e)) from e
    # read back: every other inventory and the rest of the section as it was, this one the old plus the one row
    top2, invs2 = guns._inventories(t2)
    consumables._same_outside(top, invs, top2, invs2, {nth})
    items._verify(invs[nth], invs2[nth], WHO, values, new_parents, new_items, [], None)
    after = guns._view(invs2[nth], WHO)
    mine = [r for r in after['rows'] if r['item'] == piece.item]
    if len(mine) != 1 or mine[0]['slot'] != POCKET or mine[0]['list'] != 1 or mine[0]['parent_guid'] != view['root']:
        raise fl.FeatureError('verify_failed')
    if _state(after_views(invs2), flags, piece) != 'has_item':
        raise fl.FeatureError('verify_failed')
    s.set_text(SEC, t2)
    out = s.build()
    log = [{'what': 'story_fix', 'fix': piece.key, 'label': 'Story fix: ' + piece.name, 'name': piece.name,
            'character': WHO, 'item': fl.hexid(piece.item), 'slot': 'slotid_pocket', 'quantity': 1, 'items': [n, n + 1]}]
    return out, log


def apply(b, keys=(KEY,)):
    """-> (new bytes, log). Adds each wanted piece (keys: fix keys, the necklace's by default) to Lucia's pocket, only
    when read_fixes() says 'missing' for it, in the order of PIECES. A piece a character already holds ('has_item') is
    left as it is (no change, no log), so applying twice changes nothing. Refusals: 'unknown_fix' for another key,
    'fix_not_applicable' (detail: the state) for 'not_taken' and 'unknown', 'necklace_layout' when the inventory doesn't
    look as expected (the code predates the other pieces), 'item_limit' when the inventory is full, 'verify_failed' when
    the read-back finds anything but the one new row. Nothing is returned for a refusal: the save is only changed when
    every wanted piece went through."""
    keys = set(keys)
    if not keys <= set(BY_KEY):
        raise fl.FeatureError('unknown_fix')
    log = []
    for p in PIECES:
        if p.key in keys:
            b, l = _apply_one(b, p)
            log += l
    return b, log


def after_views(invs):
    return {who: guns._view(invs[nth], who) for who, nth in NTH.items()}
