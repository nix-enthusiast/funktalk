// nav — popovers (main menu, appearance, language), sidebar collapse,
// the narrow-screen drawer, and the entries flyout.
(function () {
  window.FunkTalk.add({
    name: 'nav',
    methods: {
      mountNav() {
        if (this.navBound) return;
        this.navBound = true;
        this.mountDrawer();
        const pops = [['menu', '[data-menu-toggle]'], ['settings', '[data-settings-toggle]'], ['lang', '[data-lang-toggle]']];
        pops.forEach(([name, sel]) => {
          const btn = document.querySelector(sel);
          const panel = document.querySelector('[data-pop-panel="' + name + '"]');
          if (!btn || !panel) return;
          btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const open = panel.hidden;
            this.closePops(name, panel);
            // the trigger used to set hidden directly, so closing from the
            // hamburger skipped the fade that clicking away gets
            if (open) { panel.hidden = false; panel.classList.add('is-open'); }
            else this.fadeOut(panel);
          });
        });
        document.addEventListener('click', (e) => {
          document.querySelectorAll('[data-pop-panel]').forEach((p) => {
            const name = p.getAttribute('data-pop-panel');
            if (p.hidden) return;
            if (e.target.closest('[data-pop="' + name + '"]')) return;
            this.fadeOut(p);
          });
        });
        this.mountCollapse();
        this.mountDock();
        this.mountFlyouts();
      },

      // Collapsing a rail must leave a way back, in the prototype's two
      // shapes: entries become an icon button beside the title that opens a
      // floating box; the page TOC becomes an inline <details> expand.
      mountCollapse() {
        const set = (which, hidden) => {
          document.body.classList.toggle(which + '-hidden', hidden);
          sessionStorage.setItem('funktalk-' + which, hidden ? 'hidden' : 'shown');
        };
        document.querySelectorAll('[data-entries-hide]').forEach((b) =>
          b.addEventListener('click', () => set('entries', true)));
        document.querySelectorAll('[data-toc-hide]').forEach((b) =>
          b.addEventListener('click', () => set('toc', true)));

        const h1 = document.querySelector('main h1');
        if (h1 && document.querySelector('.entries nav')) {
          // wrap the title so the button shares its first line
          const row = document.createElement('div');
          row.className = 'title-row';
          h1.parentNode.insertBefore(row, h1);
          const b = document.createElement('button');
          b.type = 'button';
          b.className = 'entries-restore';
          b.title = 'Entries';
          b.innerHTML = '<span class="material-symbols-outlined">format_list_bulleted</span>';
          b.addEventListener('click', (e) => {
            e.stopPropagation();
            if (window.innerWidth < 820) return this.openDrawer();
            if (this.railPop) return this.closeRailPop();
            this.openRailPop(b);
          });
          row.append(b, h1);
        }

        const tocNav = document.querySelector('.toc nav');
        const art = document.querySelector('main article');
        if (tocNav && art) {
          const wrap = document.createElement('div');
          wrap.className = 'toc-inline';
          const det = document.createElement('details');
          const sum = document.createElement('summary');
          // a disclosure cue: the summary is otherwise indistinguishable from
          // a heading, and the caret is styled away by the reset
          sum.innerHTML = '<span class="toc-cue material-symbols-outlined">play_arrow</span><span>On this page</span>';
          const pill = document.createElement('button');
          pill.type = 'button';
          pill.className = 'dock-pill';
          pill.textContent = 'move to sidebar';
          pill.addEventListener('click', (e) => {
            e.preventDefault();
            e.stopPropagation();
            set('toc', false);
          });
          sum.appendChild(pill);
          det.append(sum, tocNav.cloneNode(true));
          wrap.appendChild(det);
          art.parentNode.insertBefore(wrap, art);
          // The page TOC lives in the right rail when there is room and in this
          // disclosure when there is not. Crossing that line hands it over, so
          // its open state must not survive: an expanded rail would otherwise
          // arrive as an expanded disclosure sitting on top of the article.
          const band = (w) => (w < 820 ? 'narrow' : (w < 1180 ? 'mid' : 'wide'));
          let tocBand = band(window.innerWidth);
          window.addEventListener('resize', () => {
            const now = band(window.innerWidth);
            if (now === tocBand) return;
            tocBand = now;
            det.open = false;
          });
        }

        if (sessionStorage.getItem('funktalk-entries') === 'hidden') document.body.classList.add('entries-hidden');
        if (sessionStorage.getItem('funktalk-toc') === 'hidden') document.body.classList.add('toc-hidden');
      },

      // The floating entries box, anchored under its button.
      openRailPop(btn) {
        const src = document.querySelector('.entries nav');
        if (!src) return;
        const box = document.createElement('div');
        box.className = 'rail-pop';
        const head = document.createElement('div');
        head.className = 'rail-pop-head';
        head.innerHTML = '<span>Entries</span>';
        const pill = document.createElement('button');
        pill.type = 'button';
        pill.className = 'dock-pill';
        pill.textContent = 'move to sidebar';
        pill.addEventListener('click', () => {
          this.closeRailPop();
          document.body.classList.remove('entries-hidden');
          sessionStorage.setItem('funktalk-entries', 'shown');
        });
        head.appendChild(pill);
        const list = src.cloneNode(true);
        list.querySelectorAll('[data-fly-bound]').forEach((el) => el.removeAttribute('data-fly-bound'));
        box.append(head, list);
        document.body.appendChild(box);
        const r = btn.getBoundingClientRect();
        box.style.left = Math.round(Math.max(10, r.left)) + 'px';
        box.style.top = Math.round(Math.min(r.bottom + 6, window.innerHeight - box.offsetHeight - 12)) + 'px';
        this.railPop = box;
        this.mountFlyouts();
        this.railAway = (e) => {
          if (box.contains(e.target) || btn.contains(e.target) || e.target === btn) return;
          this.closeRailPop();
        };
        // bind on the NEXT frame: the opening click is still propagating
        requestAnimationFrame(() => document.addEventListener('click', this.railAway));
      },
      closeRailPop() {
        const box = this.railPop;
        if (!box) return;
        this.railPop = null;
        document.removeEventListener('click', this.railAway);
        box.classList.add('is-closing');
        setTimeout(() => box.remove(), 150);
      },

      // "move to sidebar": the main menu leaves the popover and becomes a
      // block at the top of the entries rail.
      mountDock() {
        const btn = document.querySelector('[data-menu-dock]');
        const panel = document.querySelector('[data-pop-panel="menu"]');
        if (!btn || !panel) return;
        const layout = document.querySelector('.layout');
        const main = document.querySelector('main');
        if (!layout || !main) return;
        let rail = layout.querySelector('.entries');
        if (!rail) {
          rail = layout.querySelector('.menu-rail');
          if (!rail) {
            rail = document.createElement('aside');
            rail.className = 'menu-rail';
            layout.insertBefore(rail, main);
          }
        }
        const docked = sessionStorage.getItem('funktalk-menu-docked') === '1';
        const dock = (on) => {
          sessionStorage.setItem('funktalk-menu-docked', on ? '1' : '0');
          let box = rail.querySelector('.docked-menu');
          if (on) {
            if (!box) {
              box = document.createElement('div');
              box.className = 'docked-menu';
              const head = document.createElement('div');
              head.className = 'aside-head';
              head.innerHTML = '<span>Main menu</span>';
              const back = document.createElement('button');
              back.type = 'button';
              back.textContent = 'hide';
              back.addEventListener('click', () => dock(false));
              head.appendChild(back);
              box.appendChild(head);
              panel.querySelectorAll('a').forEach((a) => box.appendChild(a.cloneNode(true)));
              rail.insertBefore(box, rail.firstChild);
            }
            document.body.classList.add('menu-docked');
            this.fadeOut(panel);
            document.body.classList.remove('menu-open');
          } else {
            if (box) box.remove();
            document.body.classList.remove('menu-docked', 'menu-open');
            const mr = layout.querySelector('.menu-rail');
            if (mr && !mr.children.length) mr.remove();
          }
        };
        btn.addEventListener('click', (e) => { e.stopPropagation(); dock(true); });
        if (docked) dock(true);
      },

      // The rails scroll, so an absolutely positioned flyout gets clipped.
      // Position a fixed copy instead — works in the rail and the drawer.
      mountFlyouts() {
        document.querySelectorAll('.entry-parent').forEach((p) => {
          const kids = p.querySelector('.entry-children');
          if (!kids || p.getAttribute('data-fly-bound')) return;
          p.setAttribute('data-fly-bound', '1');
          let t;
          const show = () => {
            clearTimeout(t);
            if (window.innerWidth < 820) return;
            const r = p.getBoundingClientRect();
            const host = p.closest('.rail-pop, .entry-children.is-float');
            const rail = !host && p.closest('.entries');
            const anchorRight = host
              ? host.getBoundingClientRect().right
              : (rail ? rail.getBoundingClientRect().right : r.right);
            const gap = host ? -4 : 8;
            // Hovering along the rail quickly used to stack boxes: each parent
            // owned only its own timer, so the next one opened while the last
            // was still in its grace period. Anything not on this box's own
            // ancestor chain goes at once — no fade, so it reads as the box
            // moving rather than two boxes overlapping.
            this.closeOtherFlyouts(kids);
            kids.classList.remove('is-closing');
            kids.classList.add('is-float');
            kids.style.left = Math.round(anchorRight + gap) + 'px';
            kids.style.top = Math.round(Math.min(r.top - 8, window.innerHeight - kids.offsetHeight - 12)) + 'px';
          };
          const hide = () => {
            clearTimeout(t);
            // let the fade-out finish before the box leaves the layer
            t = setTimeout(() => {
              if (!kids.classList.contains('is-float')) return;
              kids.classList.add('is-closing');
              setTimeout(() => {
                if (!kids.classList.contains('is-closing')) return;
                kids.classList.remove('is-float', 'is-closing');
                kids.style.left = kids.style.top = '';
              }, 100);
            }, 120);
          };
          p.addEventListener('mouseenter', show);
          p.addEventListener('mouseleave', hide);
          kids.addEventListener('mouseenter', () => clearTimeout(t));
          kids.addEventListener('mouseleave', hide);
        });
      },
      closeOtherFlyouts(keep) {
        document.querySelectorAll('.entry-children.is-float').forEach((k) => {
          if (k === keep || k.contains(keep)) return;
          k.classList.remove('is-float', 'is-closing');
          k.style.left = k.style.top = '';
        });
      },
      // Under 820px the sidebars are hidden, so the header hamburger opens a
      // drawer holding the main menu and the current portal's entries.
      mountDrawer() {
        const btn = document.querySelector('[data-menu-toggle]');
        if (!btn) return;
        const drawer = document.createElement('div');
        drawer.className = 'drawer';
        drawer.hidden = true;
        drawer.innerHTML = '<div class="drawer-scrim"></div><div class="drawer-panel scr"></div>';
        document.body.appendChild(drawer);
        const panel = drawer.querySelector('.drawer-panel');
        const close = () => { drawer.hidden = true; document.body.classList.remove('drawer-open'); };
        drawer.querySelector('.drawer-scrim').addEventListener('click', close);
        document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });

        this.openDrawer = () => {
          if (!panel.childElementCount) {
            const head = document.createElement('div');
            head.className = 'aside-head';
            head.innerHTML = '<span>Main menu</span>';
            const x = document.createElement('button');
            x.type = 'button';
            x.innerHTML = '<span class="material-symbols-outlined">close</span>';
            x.addEventListener('click', close);
            head.appendChild(x);
            panel.appendChild(head);
            document.querySelectorAll('[data-pop-panel="menu"] a').forEach((a) => {
              const c = a.cloneNode(true);
              c.className = 'drawer-link';
              panel.appendChild(c);
            });
            const entries = document.querySelector('.entries nav');
            if (entries) {
              const h2 = document.createElement('div');
              h2.className = 'aside-head';
              h2.innerHTML = '<span>Entries</span>';
              const dl = entries.cloneNode(true);
              dl.querySelectorAll('[data-fly-bound]').forEach((el) => el.removeAttribute('data-fly-bound'));
              panel.append(h2, dl);
            }
          }
          drawer.hidden = false;
          document.body.classList.add('drawer-open');
        };

        btn.addEventListener('click', (e) => {
          if (window.innerWidth >= 820) return;
          e.stopPropagation();
          this.closePops();
          this.openDrawer();
        }, true);
      },
      closePops(keep, panel) {
        document.querySelectorAll('[data-pop-panel]').forEach((p) => {
          if (p.hidden || p.getAttribute('data-pop-panel') === keep) return;
          // a nested popover lives inside its parent: closing the parent
          // would take the child with it
          if (panel && (p.contains(panel) || panel.contains(p))) return;
          this.fadeOut(p);
        });
      },
      fadeOut(p) {
        if (p.hidden) return;
        p.classList.remove('is-open');
        p.classList.add('is-closing');
        setTimeout(() => { p.hidden = true; p.classList.remove('is-closing'); }, 140);
      }
    },
    render: function () { this.mountNav(); }
  });
})();
