"""Tests for Castle Math. They play the real page in a real browser.

Setup:  pip install playwright && playwright install chromium
Run:    python tests/test_castle_math.py            (add a word to run only matching tests)
"""
import json, os, pathlib, sys, traceback
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = "window.T={MATES,solved,forced,mateIn,answerMove,TOPICS,think,act,answer,fresh,push,load,draw,done,goal,result,read,tallyQ,reply,FULL,SHORT,get N(){return N},get S(){return S},get C(){return C},set S(v){S=v}};"
tests = []
def test(f): tests.append(f); return f
def check(ok, why=''):
    if not ok: raise AssertionError(why)

class Game:
    """One browser page with helpers for playing."""
    def __init__(self, browser, w=1366, h=680, touch=False, save=None, raw=False, block_storage=False):
        self.ctx = browser.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.p = self.ctx.new_page(); self.errors = []
        self.p.on('pageerror', lambda e: self.errors.append(str(e)))
        self.p.route('http://game.test/**', self.serve)
        if block_storage: self.p.add_init_script("Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})")
        if save is not None: self.p.add_init_script("if(!sessionStorage.s){sessionStorage.s=1;localStorage.setItem('mathgame-chess',%s)}" % json.dumps(save if raw else json.dumps(save)))
        self.p.goto('http://game.test/index.html')
    def serve(self, route):
        name = route.request.url.split('/')[-1]; body = (ROOT / name).read_bytes()
        if name == 'index.html': body = body.replace(b'\nstart();\n', b'\n' + HOOK.encode() + b'\nstart();\n')
        route.fulfill(body=body, content_type={'html': 'text/html', 'js': 'text/javascript'}.get(name.split('.')[-1], 'font/woff2'))
    def js(self, code, arg=None): return self.p.evaluate(code, arg)
    def new(self, moves='', len='full', opp='friend', tw='facts', tb='facts', when='all'):
        self.js("([m,set])=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();T.fresh(set);T.S.moves=m;T.load();T.draw()}", [moves.split(), dict(opp=opp, tw=tw, tb=tb, len=len, when=when)])
    def tap(self, *squares):
        for s in squares: self.js("s=>T.act('sq',s)", s)
    def solve(self): self.js("()=>{const q=T.S.q;document.getElementById('entry').value=q.d===1?q.n:q.n+'/'+q.d;T.answer()}")
    def move(self, a, b): self.tap(a, b); self.solve() if self.js('!!T.S.q') else None
    def moves(self): return self.js('T.S.moves.join(" ")')
    def text(self, id): return self.p.inner_text('#' + id)

# ---------------------------------------------------------------- chess rules
@test
def rules_match_known_move_counts(b):
    """Counts every position a few moves deep and compares with published totals."""
    g = Game(b)
    r = g.js("""()=>{const run=(fen,d)=>{const E=new Chess(fen)._raw,go=d=>{const m=E.moves();if(d===1)return m.length;let n=0;for(const x of m){E.make(x);n+=go(d-1);E.undo()}return n};return go(d)};
      return [run('rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',4),run('r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1',3),run('8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1',5),run('r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1',3)]}""")
    check(r == [197281, 97862, 674624, 9467], r)
@test
def castling_both_sides(b):
    g = Game(b); g.new('e4 e5 Nf3 Nc6 Bc4 Bc5'); g.move('e1', 'g1'); check(g.moves().endswith('O-O') and g.js("T.C.get('f1').type") == 'r')
    g.new('d4 d5 Nc3 Nc6 Bf4 Bf5 Qd2 Qd7'); g.move('e1', 'c1'); check(g.moves().endswith('O-O-O') and g.js("T.C.get('d1').type") == 'r')
    g.new('e4 e5 Nf3 Nc6 Bc4 Bc5 Ke2 a6 Ke1 a5'); g.tap('e1', 'g1'); check(g.js('!T.S.pend'), 'castled after the king had moved')
@test
def en_passant_explained_and_expires(b):
    g = Game(b); g.new('f4 a6 f5 g5'); g.tap('f5'); check(g.p.locator('.taken').get_attribute('data-a') == 'sq:g5'); g.tap('g6'); check('en passant' in g.text('why')); g.solve(); check(g.moves().endswith('fxg6') and g.js("T.C.get('g5')") is None)
    g.new('f4 a6 f5 g5 a3 a5'); g.tap('f5', 'g6'); check(g.js('!T.S.pend'))
@test
def promotion_with_and_without_capture(b):
    g = Game(b); g.new('h4 g5 hxg5 h6 gxh6 a6 h7 a5'); g.move('h7', 'g8'); check('hxg8=Q' in g.moves() and g.js("T.C.get('g8').type") == 'q')
    g.new('h4 g5 hxg5 h6 gxh6 Nf6 h7 Ng8 a3 Nf6 a4 Rg8'); g.move('h7', 'h8'); check('h8=Q' in g.moves())
@test
def pinned_and_checked_pieces(b):
    g = Game(b); g.new('e4 e5 Nc3 Bb4 d3 a6'); g.tap('c3'); check('no moves' in g.text('why'), g.text('why'))
    g.new('e4 e5 Qh5 g6 Qxe5+'); check('in check' in g.text('say')); g.tap('a7'); check("can't help" in g.text('why'))
@test
def every_ending(b):
    g = Game(b)
    for mv, want in [('f3 e5 g4 Qh4#', 'Checkmate! Black wins.'), ('e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#', 'Checkmate! White wins.'),
                     ('e3 a5 Qh5 Ra6 Qxa5 h5 h4 Rah6 Qxc7 f6 Qxd7+ Kf7 Qxb7 Qd3 Qxb8 Qh7 Qxc8 Kg6 Qe6', 'Stalemate'), ('Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1 Ng8', 'draw')]:
        g.new(mv); check(g.js('T.done()') and want.lower() in g.text('say').lower(), [mv, g.text('say')]); g.tap('e2'); check(g.js('!document.querySelector(".on")'), 'could still move')
    g.js("()=>{T.S.fen='8/8/8/4k3/8/8/4K3/8 w - - 0 1';T.S.moves=[];T.load();T.draw()}"); check('draw' in g.text('say'))

# ---------------------------------------------------------------- mini-games
@test
def mini_game_wins(b):
    g = Game(b)
    g.new('b4 e6 b5 a5 b6 a4 bxc7 a3 c8=Q+', len='short'); check('White got a pawn across' in g.text('say'), g.text('say'))
    g.new('e4 a6 Ke2 a5 Ke3 a4', len='hill'); g.move('e3', 'd4'); check('White reached the center' in g.text('say'), g.text('say'))
    g.new('e4 f5 Qh5+ g6 Qxg6+ hxg6 Bb5 a6', len='checks'); check('2 of 3 checks' in g.text('stat')); g.move('b5', 'd7'); check('White gave check three times' in g.text('say'))
    g.new('e4 d5 exd5 Qxd5 Nc3 Qxg2 Bxg2 Nc6 Bxc6+ bxc6 Qf3 Bg4', len='points'); check(g.js('[T.N.w.pts,T.N.b.pts]') == [13, 5], g.js('[T.N.w.pts,T.N.b.pts]')); g.move('f3', 'g4'); check('White captured 16 points' in g.text('say'))
@test
def checkmate_wins_mini_games(b):
    g = Game(b)
    for k in ['hill', 'points', 'checks']: g.new('f3 e5 g4 Qh4#', len=k); check('Checkmate! Black wins' in g.text('say'))
@test
def king_cannot_reach_guarded_hill(b):
    g = Game(b); g.new('e4 e5 Ke2 a6 Ke3 a5', len='hill'); g.tap('e3', 'd4'); check(g.js('!T.S.pend'), 'king walked into check')
@test
def score_questions_are_right(b):
    g = Game(b)
    for slips in range(3):
        g.new('e4 d5', len='points'); g.js('s=>T.S.slips=s', slips); g.tap('e4', 'd5'); q = g.js('T.S.q'); check(q['n'] == [1, 14, 1][slips], q)

# ---------------------------------------------------------------- checkmate puzzles
MATE = "([n,i])=>{for(const d of document.querySelectorAll('dialog[open]'))d.close();T.fresh({opp:'friend',tw:'facts',tb:'facts',when:'all',len:'mate',n,i})}"
@test
def every_puzzle_can_be_solved_by_playing_it(b):
    """Solves all 120 through the board, with Black defending, answering a question before each move."""
    g = Game(b); bad = []
    for n in (1, 2, 3):
        for i in range(40):
            g.js(MATE, [n, i]); k = 0
            while not g.js('T.done()') and k < 4:
                m = g.js('T.answerMove()')
                if not m: break
                g.move(m[:2], m[2:]); k += 1
                if not g.js('T.done()'): g.p.wait_for_timeout(720)
            if not g.js('T.C.in_checkmate()') or k != n: bad.append((n, i, k, g.moves()))
    check(not bad and not g.errors, [bad[:4], g.errors[:1]]); check('40 of 40 solved' in g.text('stat'))
@test
def each_puzzle_has_one_first_move_and_no_shortcut(b):
    g = Game(b)
    r = g.js("""()=>{const nm=i=>'abcdefgh'[i&15]+(8-(i>>4)),bad=[];for(const n of [1,2])T.MATES[n].forEach((x,i)=>{const[f,k]=x.split(' '),E=new Chess(f+' w - - 0 1')._raw,ok=E.moves().filter(m=>!m.promotion||m.promotion==='q').filter(m=>{E.make(m);const r=T.forced(E,n-1);E.undo();return r}).map(m=>nm(m.from)+nm(m.to));if(ok.join()!==k||(n>1&&T.mateIn(E,n-1)))bad.push([n,i,ok])});T.MATES[3].forEach((x,i)=>{const E=new Chess(x.split(' ')[0]+' w - - 0 1')._raw;if(T.mateIn(E,1)||T.mateIn(E,2))bad.push([3,i])});return bad}""")
    check(not r, r)
@test
def every_wrong_puzzle_move_is_put_back_with_a_reason(b):
    g = Game(b); slow = 0
    for n, i in [(1, 0), (1, 20), (2, 5), (2, 30), (3, 3), (3, 25)]:
        g.js(MATE, [n, i]); fen, key = g.js('T.C.fen()'), g.js('T.answerMove()')
        for a, z in {(m['from'], m['to']) for m in g.js('T.C.moves({verbose:true})')}:
            if a + z == key: continue
            g.tap(a, z); t = g.js("()=>{const q=T.S.q;document.getElementById('entry').value=q.n;const t=performance.now();T.answer();return performance.now()-t}"); slow = max(slow, t)
            w = g.text('why'); check(g.js('T.C.fen()') == fen and g.moves() == '' and ('Black can play' in w or 'stalemate' in w), [n, i, a + z, w])
    check(slow < 4000, f'{slow:.0f} ms'); return f'slowest check {slow/1000:.1f}s'
@test
def puzzle_buttons(b):
    g = Game(b); g.p.click('[data-a="play:mate"]'); check('checkmate in one move' in g.text('say'), g.text('say')); g.p.click('#tip'); check('Hint: the' in g.text('why')); g.p.click('#tip'); check(' to ' in g.text('why'))
    g.p.click('[data-a="mate:3"]'); check('three moves' in g.text('say')); one = g.js('T.S.set.i'); g.p.click('#next'); check(g.js('T.S.set.i') == one + 1)
    g.js(MATE, [1, 39]); m = g.js('T.answerMove()'); g.move(m[:2], m[2:]); check('is checkmate' in g.text('why') and not g.p.is_visible('#end')); g.p.click('#next'); check(g.js('T.S.set.i') == 0)
@test
def back_button_in_puzzles(b):
    g = Game(b); play = lambda: (lambda m: g.move(m[:2], m[2:]))(g.js('T.answerMove()'))
    g.js(MATE, [3, 6]); start = g.js('T.C.fen()'); check(g.p.is_disabled('#back'), 'nothing to undo yet')
    play(); g.p.click('#back'); check(g.js('T.C.fen()') == start and g.moves() == ''); g.p.wait_for_timeout(900); check(g.moves() == '', 'Black replied to a move that was taken back')
    play(); g.p.wait_for_timeout(800); mid = g.js('T.C.fen()'); play(); g.p.wait_for_timeout(800); g.p.click('#back'); check(g.js('T.C.fen()') == mid, 'should go back one turn'); check('two moves' in g.text('say'), g.text('say')); g.p.click('#back'); check(g.js('T.C.fen()') == start)
    g.p.reload(); check(g.js('T.C.fen()') == start)
    for _ in range(3): play(); g.p.wait_for_timeout(800)
    check(g.js('T.C.in_checkmate()')); g.p.click('#back'); check(not g.js('T.done()') and '1 of 40 solved' in g.text('stat') and g.text('next') == 'Skip'); play(); check(g.js('T.C.in_checkmate()') and '1 of 40 solved' in g.text('stat'))
    g.new('e4 e5'); check(not g.p.is_visible('#back'), 'shows outside puzzles')
@test
def puzzle_survives_reload(b):
    g = Game(b); g.js(MATE, [2, 3]); m = g.js('T.answerMove()'); g.move(m[:2], m[2:]); g.p.reload(); g.p.wait_for_timeout(1000); check(len(g.moves().split()) == 2, 'Black never replied'); m = g.js('T.answerMove()'); g.move(m[:2], m[2:]); check(g.js('T.C.in_checkmate()')); g.p.reload(); check('1 of 40 solved' in g.text('stat') and not g.p.is_visible('#end') and 'Next puzzle' in g.text('next'), g.text('stat'))

# ---------------------------------------------------------------- math
@test
def thirty_thousand_questions(b):
    g = Game(b)
    r = g.js(r"""()=>{const bad=[],js=t=>eval(t.replace(/(\d+)\/(\d+)/g,'($1/$2)').replace(/ of /,'*').replace(/×/g,'*').replace(/÷/g,'/').replace(/−/g,'-').replace(/²/g,'**2'));
      for(const k of ['facts','order','ints','fracs','eqs'])for(let L=1;L<4;L++)for(let i=0;i<2000;i++){const q=T.TOPICS[k][1](L),v=q.n/q.d;let ok=Number.isFinite(v);
        if(k==='eqs'){const[a,c]=q.t.split('=').map(s=>eval(s.replace(/(\d)x/g,'$1*x').replace(/x/g,'('+v+')')));ok&&=Math.abs(a-c)<1e-9}else ok&&=Math.abs(js(q.t)-v)<1e-9;
        const end=q.why.match(/−?\d+(\/\d+)?(?=\.$)/);if(!end||Math.abs(T.read(end[0])-v)>1e-9)ok=false;if(/undefined|NaN/.test(q.t+q.why))ok=false;if(!ok)bad.push([k,L,q])}return bad.slice(0,5)}""")
    check(not r, r)
@test
def every_equation_in_explanations_is_true(b):
    g = Game(b)
    r = g.js(r"""()=>{const bad=[];for(const k of ['facts','order','ints','fracs'])for(let L=1;L<4;L++)for(let i=0;i<1000;i++){const q=T.TOPICS[k][1](L);for(const s of q.why.split(/[,.:;]\s|\sso\s|\.$/)){const p=s.replace(/^[A-Za-z ]+(?=[−(\d])/,'').split(' = ');if(p.length<2)continue;const v=p.map(t=>{try{return eval(t.replace(/(\d+)\/(\d+)/g,'($1/$2)').replace(/×/g,'*').replace(/÷/g,'/').replace(/−/g,'-').replace(/²/g,'**2'))}catch{return NaN}});if(v.some(Number.isNaN))continue;if(v.some(x=>Math.abs(x-v[0])>1e-9))bad.push(s)}}return bad.slice(0,5)}""")
    check(not r, r)
@test
def fraction_explanations_use_the_fraction_shown(b):
    g = Game(b)
    r = g.js(r"""()=>{const W={half:2,third:3,fourth:4,fifth:5,sixth:6};for(let i=0;i<3000;i++){const q=T.TOPICS.fracs[1](1),d=+q.t.match(/\/(\d+)/)[1],w=q.why.match(/one (\w+)/)[1];if(W[w]!==d)return q}}""")
    check(not r, r)
@test
def typed_answers(b):
    g = Game(b)
    def right(n, d, t):
        g.new(''); g.tap('e2', 'e4'); g.js("([n,d,t])=>{T.S.q={t:'test',n,d,why:'x.'};document.getElementById('entry').value=t;T.answer()}", [n, d, t]); return 'right' if g.js('T.S.moves.length') else 'wrong' if g.js('!!T.S.miss') else 'unread'
    cases = [(12, 1, '12', 'right'), (12, 1, ' 12 ', 'right'), (12, 1, '012', 'right'), (12, 1, '12.0', 'right'), (12, 1, '12.', 'right'), (12, 1, '+12', 'right'), (12, 1, '24/2', 'right'), (12, 1, '11', 'wrong'), (12, 1, '12.003', 'wrong'),
             (-3, 1, '-3', 'right'), (-3, 1, '−3', 'right'), (-3, 1, '3', 'wrong'), (0, 1, '0', 'right'), (0, 1, '-0', 'right'), (7, 1, 'x=7', 'right'), (7, 1, 'x = 7', 'right'),
             (3, 4, '3/4', 'right'), (3, 4, '6/8', 'right'), (3, 4, '.75', 'right'), (3, 4, '0.75', 'right'), (3, 4, '3 / 4', 'right'), (3, 2, '1 1/2', 'right'), (3, 2, '11/2', 'wrong'), (3, 2, '1.5', 'right'), (-3, 2, '-1 1/2', 'right'),
             (1, 3, '.33', 'right'), (1, 3, '0.333', 'right'), (1, 3, '.3', 'wrong'), (1, 3, '.34', 'wrong'), (11, 30, '37/100', 'wrong'),
             (5, 1, '', 'unread'), (5, 1, 'five', 'unread'), (5, 1, '5/0', 'unread'), (5, 1, '--5', 'unread'), (5, 1, '5-', 'unread'), (5, 1, '/', 'unread'), (5, 1, '.', 'unread'), (5, 1, '1e1', 'unread'), (5, 1, '<b>5</b>', 'unread')]
    bad = [(n, d, t, want, got) for n, d, t, want in cases for got in [right(n, d, t)] if got != want]; check(not bad, bad)
@test
def unreadable_answer_gets_a_message(b):
    g = Game(b); g.new(''); g.tap('e2', 'e4'); g.p.fill('#entry', 'abc'); g.p.press('#entry', 'Enter'); check('number' in g.text('why').lower() if g.p.is_visible('#why') else False, 'nothing happens and nothing is said'); check(g.js('T.S.stats.w[1]') == 0, 'counted as a try')

# ---------------------------------------------------------------- playing
@test
def wrong_answer_never_moves_or_ends_turn(b):
    g = Game(b); g.new('')
    for _ in range(5): g.tap('e2', 'e4'); g.js("()=>{document.getElementById('entry').value='9999';T.answer()}"); check(g.moves() == '' and g.p.is_visible('#miss')); g.js("()=>T.act('cancel')")
    g.move('e2', 'e4'); check(g.moves() == 'e4' and g.js('T.S.stats.w.slice(0,2)') == [1, 6])
@test
def changing_move(b):
    g = Game(b); g.new(''); g.tap('g1', 'f3'); q = g.js('T.S.q.t'); g.tap('h3'); check(g.js('T.S.pend[1]') == 'h3' and g.js('T.S.q.t') == q); g.tap('b1', 'c3'); check(g.js('T.S.q.t') == q, 'question changed at the same difficulty'); g.tap('b1'); check(g.js('!T.S.pend')); g.tap('d5'); check(g.js('!document.querySelector(".on")'))
@test
def held_question_never_leaks_to_other_player(b):
    g = Game(b); g.new('e4 d5', tw='eqs', tb='facts', when='cap'); g.tap('e4', 'd5'); g.js("()=>T.act('cancel')"); g.tap('a2', 'a3'); g.tap('d5', 'e4'); check('x' not in g.js('T.S.q.t'), 'Black got White\'s question: ' + g.js('T.S.q.t'))
@test
def changing_topic_mid_game_takes_effect(b):
    g = Game(b); g.new('e4 e5'); g.tap('a2', 'a3'); g.js("()=>T.act('cancel')"); g.p.click('[data-a=menu]'); g.p.select_option('#tw', 'eqs'); g.p.click('#keep'); g.tap('a2', 'a3'); check('x' in g.js('T.S.q.t'), g.js('T.S.q.t'))
@test
def changing_opponent_mid_game_takes_effect(b):
    g = Game(b); g.new('e4 e5'); g.p.click('[data-a=menu]'); g.p.select_option('#opp', 'easy'); g.p.click('#keep'); check('Computer' in g.text('stat'), 'opponent choice was ignored'); g.move('a2', 'a3'); g.p.wait_for_timeout(1500); check(len(g.moves().split()) == 4)
@test
def clicks_ignored_while_computer_thinks(b):
    g = Game(b); g.new('', opp='hard'); g.move('e2', 'e4')
    for s in ['d2', 'd4', 'a7', 'a6', 'e4', 'e5']: g.tap(s)
    check(g.moves() == 'e4'); g.p.wait_for_timeout(3000); check(len(g.moves().split()) == 2, g.moves())
@test
def new_game_during_computer_turn(b):
    g = Game(b); g.new('', opp='easy'); g.move('e2', 'e4'); g.p.click('[data-a=menu]'); g.p.click('[data-a="play:full"]'); g.p.wait_for_timeout(1500); check(g.moves() == '', 'old computer move landed in the new game')
@test
def new_game_right_after_winning(b):
    g = Game(b); g.new('f3 e5 g4'); g.move('d8', 'h4'); g.p.click('[data-a=menu]'); g.p.click('[data-a="play:full"]'); g.p.wait_for_timeout(1200); check(not g.p.is_visible('#end'), 'the old result popped up over the new game')
@test
def result_does_not_cover_open_menu(b):
    g = Game(b); g.new('f3 e5 g4'); g.move('d8', 'h4'); g.p.click('[data-a=menu]'); g.p.wait_for_timeout(1200); check(not g.p.is_visible('#end')); 
@test
def end_screen_buttons(b):
    g = Game(b); g.new('f3 e5 g4'); g.move('d8', 'h4'); g.p.wait_for_timeout(900); check('Black wins' in g.text('endh')); g.p.click('[data-a=look]'); check(not g.p.is_visible('#end'))
    g.p.click('[data-a=menu]'); check(not g.p.is_visible('#keep')); g.p.click('[data-a="play:hill"]'); check(g.js('T.S.set.len') == 'hill')
    g.new('f3 e5 g4'); g.move('d8', 'h4'); g.p.wait_for_timeout(900); g.p.click('[data-a=new2]'); check(g.moves() == '')
@test
def computer_plays_legal_moves_in_random_positions(b):
    g = Game(b)
    r = g.js("""()=>{const nm=i=>'abcdefgh'[i&15]+(8-(i>>4)),out={bad:[],slow:0,n:0};for(const k of ['short','hill','points','checks','full'])for(let i=0;i<30;i++){T.fresh({opp:'friend',tw:'facts',tb:'facts',len:k,when:'all'});const n=4+i*2;for(let j=0;j<n&&!T.done();j++){const m=T.C.moves();T.S.moves.push(m[Math.floor(Math.random()*m.length)]);T.load()}if(T.done())continue;
      for(const lv of ['easy','hard']){const f=T.C.fen(),N0=JSON.stringify(T.N),t=performance.now(),m=T.think(T.C,lv);out.slow=Math.max(out.slow,performance.now()-t);out.n++;if(T.C.fen()!==f||JSON.stringify(T.N)!==N0)out.bad.push('changed the game '+k);if(!m||!T.C.moves({verbose:true}).some(x=>x.from===nm(m.from)&&x.to===nm(m.to)))out.bad.push('illegal '+k)}}return out}""")
    check(not r['bad'] and r['slow'] < 3500, r); return f"{r['n']} positions, slowest move {r['slow']/1000:.1f}s"
@test
def computer_takes_a_win_and_knows_real_wins(b):
    g = Game(b)
    pick = "lv=>{const nm=i=>'abcdefgh'[i&15]+(8-(i>>4)),m=T.think(T.C,lv);return nm(m.from)+nm(m.to)}"
    for lv in ['easy', 'hard']:
        for _ in range(6):
            g.new('f3 e5 g4'); 
            if lv == 'hard': check(g.js(pick, lv) == 'd8h4', 'missed mate in one')
            g.new('a3 e5 a4 Ke7 a5 Ke6 b3', len='hill'); check(g.js(pick, lv) == 'e6d5', 'missed a hill win: ' + g.js(pick, lv))
@test
def long_random_play(b):
    """Presses thousands of random controls and checks the game stays consistent."""
    g = Game(b)
    r = g.js("""async()=>{const R=n=>Math.floor(Math.random()*n),A=a=>a[R(a.length)],bad=new Set();let done=0,mv=0;const sq=()=>'abcdefgh'[R(8)]+(1+R(8));
      for(let i=0;i<9000;i++){const r=Math.random(),o=[...document.querySelectorAll('dialog[open]')];
        if(o.length){const bs=[...o.at(-1).querySelectorAll('button:not([hidden])')].filter(b=>b.offsetParent);if(Math.random()<.3)for(const s of o.at(-1).querySelectorAll('select')){s.value=A([...s.options]).value;s.dispatchEvent(new Event('change',{bubbles:true}))}A(bs).click()}
        else if(r<.45){const m=T.C.moves({verbose:true});if(m.length&&!T.S.pend){const x=A(m);T.act('sq',x.from);T.act('sq',x.to)}else T.act('sq',sq())}
        else if(r<.8&&T.S.q&&!T.S.miss){entry.value=Math.random()<.75?(T.S.q.d===1?T.S.q.n:T.S.q.n+'/'+T.S.q.d):A(['','abc','99','-1','1/0']);T.answer()}
        else if(r<.93)T.act('sq',sq());else if(r<.985)A([...document.querySelectorAll('#game button')].filter(b=>b.offsetParent)).click();else T.act('menu');
        if(i%40===0)await new Promise(f=>setTimeout(f,i%400===0?800:0));
        const C2=new Chess(T.S.fen);for(const m of T.S.moves)if(!C2.move(m))bad.add('move list broken');if(C2.fen()!==T.C.fen())bad.add('board and list differ');
        if(T.S.pend&&!T.S.q)bad.add('move waiting with no question');if(!T.S.pend&&T.S.q)bad.add('question with no move');const st=T.S.stats;if(st.w[0]>st.w[1]||st.b[0]>st.b[1])bad.add('stats');
        if(T.done())done++;mv=Math.max(mv,T.S.moves.length)}return{bad:[...bad],done,mv}}""")
    check(not r['bad'], r); return f"9000 random actions, longest game {r['mv']} moves"

# ---------------------------------------------------------------- saving
@test
def reload_in_every_state(b):
    g = Game(b); g.new('e4 e5'); g.tap('g1', 'f3'); q = g.js('T.S.q.t'); g.p.reload(); check(g.p.is_visible('#ask') and g.js('T.S.q.t') == q, 'lost the question'); g.solve(); check(g.moves() == 'e4 e5 Nf3')
    g.tap('a7', 'a6'); g.js("()=>{document.getElementById('entry').value='9999';T.answer()}"); g.p.reload(); check(g.p.is_visible('#miss'), 'lost the explanation'); g.p.click('[data-a=again]'); g.solve(); check(g.moves().endswith('a6'))
    g.new('', opp='easy'); g.move('e2', 'e4'); g.p.reload(); g.p.wait_for_timeout(1500); check(len(g.moves().split()) == 2, 'computer never moved after reload')
    g.new('f3 e5 g4'); g.move('d8', 'h4'); g.p.reload(); g.p.wait_for_timeout(100); check(g.p.is_visible('#end'))
@test
def damaged_saves_still_open(b):
    ok = dict(set=dict(opp='easy', tw='facts', tb='facts', len='full', when='all'), fen='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1', moves=[], stats=dict(w=[0, 0], b=[0, 0]))
    bad = []
    for name, save, raw in [('not JSON', '{oops', True), ('null', 'null', True), ('illegal move', {**ok, 'moves': ['e4', 'Zz9']}, False), ('missing moves', {k: v for k, v in ok.items() if k != 'moves'}, False), ('unknown topic', {**ok, 'set': {**ok['set'], 'tw': 'calculus'}}, False),
                            ('unknown game', {**ok, 'set': {**ok['set'], 'len': 'zzz'}}, False), ('bad board', {**ok, 'fen': 'xx'}, False), ('missing stats', {k: v for k, v in ok.items() if k != 'stats'}, False), ('question without move', {**ok, 'q': {'t': '1', 'n': 1, 'd': 1, 'why': 'x'}}, False)]:
        g = Game(b, save=save, raw=raw)
        try:
            g.js("()=>document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); check(g.p.locator('#board button').count() == 64, 'no board'); g.p.click('[data-a="sq:e2"]', timeout=1500); g.p.click('[data-a="sq:e4"]', timeout=1500); check(g.p.is_visible('#ask'), 'cannot play'); check(not g.errors, g.errors[:1])
        except Exception as e: bad.append((name, str(e).split('\n')[0][:80]))
        g.ctx.close()
    check(not bad, bad)
@test
def works_with_storage_blocked(b):
    g = Game(b, block_storage=True); g.p.click('[data-a="play:full"]'); g.move('e2', 'e4'); check(g.moves() == 'e4' and not g.errors, g.errors)

# ---------------------------------------------------------------- screens, keyboard, accessibility
SIZES = [(320, 568, 1), (360, 640, 1), (390, 760, 1), (430, 932, 1), (667, 375, 1), (844, 390, 1), (768, 1024, 1), (820, 1180, 1), (1024, 768, 1), (1024, 600, 0), (1280, 580, 0), (1366, 620, 0), (1366, 768, 0), (1920, 1080, 0), (683, 384, 0)]
@test
def fits_every_screen(b):
    bad = []
    for w, h, touch in SIZES:
        g = Game(b, w, h, bool(touch)); g.p.wait_for_timeout(60); 
        if g.js('document.documentElement.scrollWidth>innerWidth'): bad.append((w, h, 'start screen scrolls sideways'))
        g.new('e4 d5', len='points'); g.js('()=>T.S.slips=2'); g.tap('e4', 'd5')
        r = g.js("""()=>{const a=document.querySelector('#ask .solid');a.scrollIntoView({block:'nearest'});const r=a.getBoundingClientRect(),B=document.getElementById('board').getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return{reach:hit===a,side:document.documentElement.scrollWidth>innerWidth,board:Math.round(B.width),square:Math.abs(B.width-B.height)<2}}""")
        if not r['reach']: bad.append((w, h, 'Answer button cannot be reached'))
        if r['side']: bad.append((w, h, 'scrolls sideways'))
        if r['board'] < min(w, h) * .72 or not r['square']: bad.append((w, h, f"board only {r['board']}px"))
        g.ctx.close()
    check(not bad, bad)
@test
def text_never_overlaps_in_player_rows(b):
    g = Game(b, 320, 568, True); g.new('e4 e5', len='points', tw='ints', tb='ints'); r = g.js("[...document.querySelectorAll('#stat div')].map(d=>{const[,,t,s]=d.children;return Math.round(s.getBoundingClientRect().left-(t.getBoundingClientRect().left+t.scrollWidth))})"); check(all(x >= 0 for x in r), f'topic runs into the score by {-min(r)}px')
@test
def keyboard_only_game(b):
    g = Game(b); K = g.p.keyboard; g.p.select_option('#opp', 'friend'); g.p.focus('[data-a="play:full"]'); K.press('Enter'); g.p.focus('#board [tabindex="0"]'); check(g.js('document.activeElement.dataset.a') == 'sq:e2')
    K.press('Enter'); K.press('ArrowUp'); K.press('ArrowUp'); K.press('Enter'); check(g.js('document.activeElement.id') == 'entry'); K.press('Escape'); check((g.js('document.activeElement.dataset.a') or '').startswith('sq:'), 'Escape loses your place')
    g.new(''); g.p.focus('#board [tabindex="0"]'); 
    for _ in range(12): K.press('ArrowLeft'); K.press('ArrowDown')
    check(g.js('document.activeElement.dataset.a') == 'sq:a1')
@test
def touch_only_game(b):
    g = Game(b, 390, 760, True); g.p.select_option('#opp', 'friend'); g.p.tap('[data-a="play:full"]'); g.p.tap('[data-a="sq:e2"]'); g.p.tap('[data-a="sq:e4"]'); g.p.tap('[data-a="key:7"]'); g.p.tap('[data-a="key:Del"]')
    for c in str(g.js('T.S.q.n')): g.p.tap(f'[data-a="key:{c}"]')
    g.p.tap('#ask .solid'); check(g.moves() == 'e4')
@test
def accessibility_scan(b):
    axe = os.environ.get('AXE'); 
    if not axe: return 'skipped (set AXE to the path of axe.min.js to run it)'
    g = Game(b); bad = set(); src = open(axe).read(); g.p.evaluate(src)
    run = "async()=>(await axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']})).violations.map(v=>v.id+': '+v.nodes.slice(0,2).map(n=>n.target+' '+(n.any[0]?.message||'').slice(0,110)).join(' | '))"
    for look in ['club', 'walnut', 'graph', 'coast', 'night', 'contrast']:
        g.js("()=>document.querySelectorAll('dialog[open]').forEach(d=>d.close())"); g.js("k=>{T.act('menu');T.act('look2',k)}", look); [bad.add(look + ' start: ' + v) for v in g.js(run)]
        g.new('e4 d5', len='points'); g.tap('e4', 'd5'); [bad.add(look + ' question: ' + v) for v in g.js(run)]; g.js("()=>{document.getElementById('entry').value='999';T.answer()}"); [bad.add(look + ' wrong: ' + v) for v in g.js(run)]
    check(not bad, sorted(bad))

if __name__ == '__main__':
    only = sys.argv[1] if len(sys.argv) > 1 else ''; failed = 0
    with sync_playwright() as pw:
        exe = os.environ.get('CHROME'); browser = pw.chromium.launch(**({'executable_path': exe} if exe else {}))
        for t in tests:
            if only not in t.__name__: continue
            try: note = t(browser); print('PASS ', t.__name__, f'({note})' if note else '', flush=True)
            except Exception as e: failed += 1; print('FAIL ', t.__name__, '->', str(e)[:900] or traceback.format_exc()[-300:], flush=True)
            for c in browser.contexts: c.close()
        browser.close()
    print('\nAll tests passed.' if not failed else f'\n{failed} failed.'); sys.exit(failed > 0)
