/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const Oe = globalThis, Ze = Oe.ShadowRoot && (Oe.ShadyCSS === void 0 || Oe.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Ye = Symbol(), rt = /* @__PURE__ */ new WeakMap();
let At = class {
  constructor(e, i, s) {
    if (this._$cssResult$ = !0, s !== Ye) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = i;
  }
  get styleSheet() {
    let e = this.o;
    const i = this.t;
    if (Ze && e === void 0) {
      const s = i !== void 0 && i.length === 1;
      s && (e = rt.get(i)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), s && rt.set(i, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Bt = (t) => new At(typeof t == "string" ? t : t + "", void 0, Ye), B = (t, ...e) => {
  const i = t.length === 1 ? t[0] : e.reduce((s, r, n) => s + ((o) => {
    if (o._$cssResult$ === !0) return o.cssText;
    if (typeof o == "number") return o;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + o + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(r) + t[n + 1], t[0]);
  return new At(i, t, Ye);
}, Wt = (t, e) => {
  if (Ze) t.adoptedStyleSheets = e.map((i) => i instanceof CSSStyleSheet ? i : i.styleSheet);
  else for (const i of e) {
    const s = document.createElement("style"), r = Oe.litNonce;
    r !== void 0 && s.setAttribute("nonce", r), s.textContent = i.cssText, t.appendChild(s);
  }
}, nt = Ze ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let i = "";
  for (const s of e.cssRules) i += s.cssText;
  return Bt(i);
})(t) : t;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const { is: Ft, defineProperty: Gt, getOwnPropertyDescriptor: Jt, getOwnPropertyNames: Kt, getOwnPropertySymbols: Zt, getPrototypeOf: Yt } = Object, G = globalThis, ot = G.trustedTypes, Xt = ot ? ot.emptyScript : "", Ne = G.reactiveElementPolyfillSupport, ue = (t, e) => t, Me = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? Xt : null;
      break;
    case Object:
    case Array:
      t = t == null ? t : JSON.stringify(t);
  }
  return t;
}, fromAttribute(t, e) {
  let i = t;
  switch (e) {
    case Boolean:
      i = t !== null;
      break;
    case Number:
      i = t === null ? null : Number(t);
      break;
    case Object:
    case Array:
      try {
        i = JSON.parse(t);
      } catch {
        i = null;
      }
  }
  return i;
} }, Xe = (t, e) => !Ft(t, e), at = { attribute: !0, type: String, converter: Me, reflect: !1, useDefault: !1, hasChanged: Xe };
Symbol.metadata ?? (Symbol.metadata = Symbol("metadata")), G.litPropertyMetadata ?? (G.litPropertyMetadata = /* @__PURE__ */ new WeakMap());
let ae = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ?? (this.l = [])).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, i = at) {
    if (i.state && (i.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((i = Object.create(i)).wrapped = !0), this.elementProperties.set(e, i), !i.noAccessor) {
      const s = Symbol(), r = this.getPropertyDescriptor(e, s, i);
      r !== void 0 && Gt(this.prototype, e, r);
    }
  }
  static getPropertyDescriptor(e, i, s) {
    const { get: r, set: n } = Jt(this.prototype, e) ?? { get() {
      return this[i];
    }, set(o) {
      this[i] = o;
    } };
    return { get: r, set(o) {
      const a = r == null ? void 0 : r.call(this);
      n == null || n.call(this, o), this.requestUpdate(e, a, s);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? at;
  }
  static _$Ei() {
    if (this.hasOwnProperty(ue("elementProperties"))) return;
    const e = Yt(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(ue("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(ue("properties"))) {
      const i = this.properties, s = [...Kt(i), ...Zt(i)];
      for (const r of s) this.createProperty(r, i[r]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const i = litPropertyMetadata.get(e);
      if (i !== void 0) for (const [s, r] of i) this.elementProperties.set(s, r);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [i, s] of this.elementProperties) {
      const r = this._$Eu(i, s);
      r !== void 0 && this._$Eh.set(r, i);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const i = [];
    if (Array.isArray(e)) {
      const s = new Set(e.flat(1 / 0).reverse());
      for (const r of s) i.unshift(nt(r));
    } else e !== void 0 && i.push(nt(e));
    return i;
  }
  static _$Eu(e, i) {
    const s = i.attribute;
    return s === !1 ? void 0 : typeof s == "string" ? s : typeof e == "string" ? e.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    var e;
    this._$ES = new Promise((i) => this.enableUpdating = i), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), (e = this.constructor.l) == null || e.forEach((i) => i(this));
  }
  addController(e) {
    var i;
    (this._$EO ?? (this._$EO = /* @__PURE__ */ new Set())).add(e), this.renderRoot !== void 0 && this.isConnected && ((i = e.hostConnected) == null || i.call(e));
  }
  removeController(e) {
    var i;
    (i = this._$EO) == null || i.delete(e);
  }
  _$E_() {
    const e = /* @__PURE__ */ new Map(), i = this.constructor.elementProperties;
    for (const s of i.keys()) this.hasOwnProperty(s) && (e.set(s, this[s]), delete this[s]);
    e.size > 0 && (this._$Ep = e);
  }
  createRenderRoot() {
    const e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return Wt(e, this.constructor.elementStyles), e;
  }
  connectedCallback() {
    var e;
    this.renderRoot ?? (this.renderRoot = this.createRenderRoot()), this.enableUpdating(!0), (e = this._$EO) == null || e.forEach((i) => {
      var s;
      return (s = i.hostConnected) == null ? void 0 : s.call(i);
    });
  }
  enableUpdating(e) {
  }
  disconnectedCallback() {
    var e;
    (e = this._$EO) == null || e.forEach((i) => {
      var s;
      return (s = i.hostDisconnected) == null ? void 0 : s.call(i);
    });
  }
  attributeChangedCallback(e, i, s) {
    this._$AK(e, s);
  }
  _$ET(e, i) {
    var n;
    const s = this.constructor.elementProperties.get(e), r = this.constructor._$Eu(e, s);
    if (r !== void 0 && s.reflect === !0) {
      const o = (((n = s.converter) == null ? void 0 : n.toAttribute) !== void 0 ? s.converter : Me).toAttribute(i, s.type);
      this._$Em = e, o == null ? this.removeAttribute(r) : this.setAttribute(r, o), this._$Em = null;
    }
  }
  _$AK(e, i) {
    var n, o;
    const s = this.constructor, r = s._$Eh.get(e);
    if (r !== void 0 && this._$Em !== r) {
      const a = s.getPropertyOptions(r), l = typeof a.converter == "function" ? { fromAttribute: a.converter } : ((n = a.converter) == null ? void 0 : n.fromAttribute) !== void 0 ? a.converter : Me;
      this._$Em = r;
      const d = l.fromAttribute(i, a.type);
      this[r] = d ?? ((o = this._$Ej) == null ? void 0 : o.get(r)) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, i, s) {
    var r;
    if (e !== void 0) {
      const n = this.constructor, o = this[e];
      if (s ?? (s = n.getPropertyOptions(e)), !((s.hasChanged ?? Xe)(o, i) || s.useDefault && s.reflect && o === ((r = this._$Ej) == null ? void 0 : r.get(e)) && !this.hasAttribute(n._$Eu(e, s)))) return;
      this.C(e, i, s);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, i, { useDefault: s, reflect: r, wrapped: n }, o) {
    s && !(this._$Ej ?? (this._$Ej = /* @__PURE__ */ new Map())).has(e) && (this._$Ej.set(e, o ?? i ?? this[e]), n !== !0 || o !== void 0) || (this._$AL.has(e) || (this.hasUpdated || s || (i = void 0), this._$AL.set(e, i)), r === !0 && this._$Em !== e && (this._$Eq ?? (this._$Eq = /* @__PURE__ */ new Set())).add(e));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (i) {
      Promise.reject(i);
    }
    const e = this.scheduleUpdate();
    return e != null && await e, !this.isUpdatePending;
  }
  scheduleUpdate() {
    return this.performUpdate();
  }
  performUpdate() {
    var s;
    if (!this.isUpdatePending) return;
    if (!this.hasUpdated) {
      if (this.renderRoot ?? (this.renderRoot = this.createRenderRoot()), this._$Ep) {
        for (const [n, o] of this._$Ep) this[n] = o;
        this._$Ep = void 0;
      }
      const r = this.constructor.elementProperties;
      if (r.size > 0) for (const [n, o] of r) {
        const { wrapped: a } = o, l = this[n];
        a !== !0 || this._$AL.has(n) || l === void 0 || this.C(n, void 0, o, l);
      }
    }
    let e = !1;
    const i = this._$AL;
    try {
      e = this.shouldUpdate(i), e ? (this.willUpdate(i), (s = this._$EO) == null || s.forEach((r) => {
        var n;
        return (n = r.hostUpdate) == null ? void 0 : n.call(r);
      }), this.update(i)) : this._$EM();
    } catch (r) {
      throw e = !1, this._$EM(), r;
    }
    e && this._$AE(i);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    var i;
    (i = this._$EO) == null || i.forEach((s) => {
      var r;
      return (r = s.hostUpdated) == null ? void 0 : r.call(s);
    }), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
  }
  _$EM() {
    this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
  }
  get updateComplete() {
    return this.getUpdateComplete();
  }
  getUpdateComplete() {
    return this._$ES;
  }
  shouldUpdate(e) {
    return !0;
  }
  update(e) {
    this._$Eq && (this._$Eq = this._$Eq.forEach((i) => this._$ET(i, this[i]))), this._$EM();
  }
  updated(e) {
  }
  firstUpdated(e) {
  }
};
ae.elementStyles = [], ae.shadowRootOptions = { mode: "open" }, ae[ue("elementProperties")] = /* @__PURE__ */ new Map(), ae[ue("finalized")] = /* @__PURE__ */ new Map(), Ne == null || Ne({ ReactiveElement: ae }), (G.reactiveElementVersions ?? (G.reactiveElementVersions = [])).push("2.1.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ge = globalThis, Ce = ge.trustedTypes, lt = Ce ? Ce.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, Ot = "$lit$", F = `lit$${Math.random().toFixed(9).slice(2)}$`, Mt = "?" + F, Qt = `<${Mt}>`, te = document, me = () => te.createComment(""), _e = (t) => t === null || typeof t != "object" && typeof t != "function", Qe = Array.isArray, ei = (t) => Qe(t) || typeof (t == null ? void 0 : t[Symbol.iterator]) == "function", He = `[ 	
\f\r]`, pe = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ct = /-->/g, dt = />/g, Y = RegExp(`>|${He}(?:([^\\s"'>=/]+)(${He}*=${He}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), ht = /'/g, pt = /"/g, Ct = /^(?:script|style|textarea|title)$/i, Et = (t) => (e, ...i) => ({ _$litType$: t, strings: e, values: i }), c = Et(1), ti = Et(2), ce = Symbol.for("lit-noChange"), u = Symbol.for("lit-nothing"), ut = /* @__PURE__ */ new WeakMap(), X = te.createTreeWalker(te, 129);
function zt(t, e) {
  if (!Qe(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return lt !== void 0 ? lt.createHTML(e) : e;
}
const ii = (t, e) => {
  const i = t.length - 1, s = [];
  let r, n = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", o = pe;
  for (let a = 0; a < i; a++) {
    const l = t[a];
    let d, h, p = -1, g = 0;
    for (; g < l.length && (o.lastIndex = g, h = o.exec(l), h !== null); ) g = o.lastIndex, o === pe ? h[1] === "!--" ? o = ct : h[1] !== void 0 ? o = dt : h[2] !== void 0 ? (Ct.test(h[2]) && (r = RegExp("</" + h[2], "g")), o = Y) : h[3] !== void 0 && (o = Y) : o === Y ? h[0] === ">" ? (o = r ?? pe, p = -1) : h[1] === void 0 ? p = -2 : (p = o.lastIndex - h[2].length, d = h[1], o = h[3] === void 0 ? Y : h[3] === '"' ? pt : ht) : o === pt || o === ht ? o = Y : o === ct || o === dt ? o = pe : (o = Y, r = void 0);
    const v = o === Y && t[a + 1].startsWith("/>") ? " " : "";
    n += o === pe ? l + Qt : p >= 0 ? (s.push(d), l.slice(0, p) + Ot + l.slice(p) + F + v) : l + F + (p === -2 ? a : v);
  }
  return [zt(t, n + (t[i] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), s];
};
class fe {
  constructor({ strings: e, _$litType$: i }, s) {
    let r;
    this.parts = [];
    let n = 0, o = 0;
    const a = e.length - 1, l = this.parts, [d, h] = ii(e, i);
    if (this.el = fe.createElement(d, s), X.currentNode = this.el.content, i === 2 || i === 3) {
      const p = this.el.content.firstChild;
      p.replaceWith(...p.childNodes);
    }
    for (; (r = X.nextNode()) !== null && l.length < a; ) {
      if (r.nodeType === 1) {
        if (r.hasAttributes()) for (const p of r.getAttributeNames()) if (p.endsWith(Ot)) {
          const g = h[o++], v = r.getAttribute(p).split(F), f = /([.?@])?(.*)/.exec(g);
          l.push({ type: 1, index: n, name: f[2], strings: v, ctor: f[1] === "." ? ri : f[1] === "?" ? ni : f[1] === "@" ? oi : Ee }), r.removeAttribute(p);
        } else p.startsWith(F) && (l.push({ type: 6, index: n }), r.removeAttribute(p));
        if (Ct.test(r.tagName)) {
          const p = r.textContent.split(F), g = p.length - 1;
          if (g > 0) {
            r.textContent = Ce ? Ce.emptyScript : "";
            for (let v = 0; v < g; v++) r.append(p[v], me()), X.nextNode(), l.push({ type: 2, index: ++n });
            r.append(p[g], me());
          }
        }
      } else if (r.nodeType === 8) if (r.data === Mt) l.push({ type: 2, index: n });
      else {
        let p = -1;
        for (; (p = r.data.indexOf(F, p + 1)) !== -1; ) l.push({ type: 7, index: n }), p += F.length - 1;
      }
      n++;
    }
  }
  static createElement(e, i) {
    const s = te.createElement("template");
    return s.innerHTML = e, s;
  }
}
function de(t, e, i = t, s) {
  var o, a;
  if (e === ce) return e;
  let r = s !== void 0 ? (o = i._$Co) == null ? void 0 : o[s] : i._$Cl;
  const n = _e(e) ? void 0 : e._$litDirective$;
  return (r == null ? void 0 : r.constructor) !== n && ((a = r == null ? void 0 : r._$AO) == null || a.call(r, !1), n === void 0 ? r = void 0 : (r = new n(t), r._$AT(t, i, s)), s !== void 0 ? (i._$Co ?? (i._$Co = []))[s] = r : i._$Cl = r), r !== void 0 && (e = de(t, r._$AS(t, e.values), r, s)), e;
}
class si {
  constructor(e, i) {
    this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = i;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(e) {
    const { el: { content: i }, parts: s } = this._$AD, r = ((e == null ? void 0 : e.creationScope) ?? te).importNode(i, !0);
    X.currentNode = r;
    let n = X.nextNode(), o = 0, a = 0, l = s[0];
    for (; l !== void 0; ) {
      if (o === l.index) {
        let d;
        l.type === 2 ? d = new be(n, n.nextSibling, this, e) : l.type === 1 ? d = new l.ctor(n, l.name, l.strings, this, e) : l.type === 6 && (d = new ai(n, this, e)), this._$AV.push(d), l = s[++a];
      }
      o !== (l == null ? void 0 : l.index) && (n = X.nextNode(), o++);
    }
    return X.currentNode = te, r;
  }
  p(e) {
    let i = 0;
    for (const s of this._$AV) s !== void 0 && (s.strings !== void 0 ? (s._$AI(e, s, i), i += s.strings.length - 2) : s._$AI(e[i])), i++;
  }
}
class be {
  get _$AU() {
    var e;
    return ((e = this._$AM) == null ? void 0 : e._$AU) ?? this._$Cv;
  }
  constructor(e, i, s, r) {
    this.type = 2, this._$AH = u, this._$AN = void 0, this._$AA = e, this._$AB = i, this._$AM = s, this.options = r, this._$Cv = (r == null ? void 0 : r.isConnected) ?? !0;
  }
  get parentNode() {
    let e = this._$AA.parentNode;
    const i = this._$AM;
    return i !== void 0 && (e == null ? void 0 : e.nodeType) === 11 && (e = i.parentNode), e;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(e, i = this) {
    e = de(this, e, i), _e(e) ? e === u || e == null || e === "" ? (this._$AH !== u && this._$AR(), this._$AH = u) : e !== this._$AH && e !== ce && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ei(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== u && _e(this._$AH) ? this._$AA.nextSibling.data = e : this.T(te.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    var n;
    const { values: i, _$litType$: s } = e, r = typeof s == "number" ? this._$AC(e) : (s.el === void 0 && (s.el = fe.createElement(zt(s.h, s.h[0]), this.options)), s);
    if (((n = this._$AH) == null ? void 0 : n._$AD) === r) this._$AH.p(i);
    else {
      const o = new si(r, this), a = o.u(this.options);
      o.p(i), this.T(a), this._$AH = o;
    }
  }
  _$AC(e) {
    let i = ut.get(e.strings);
    return i === void 0 && ut.set(e.strings, i = new fe(e)), i;
  }
  k(e) {
    Qe(this._$AH) || (this._$AH = [], this._$AR());
    const i = this._$AH;
    let s, r = 0;
    for (const n of e) r === i.length ? i.push(s = new be(this.O(me()), this.O(me()), this, this.options)) : s = i[r], s._$AI(n), r++;
    r < i.length && (this._$AR(s && s._$AB.nextSibling, r), i.length = r);
  }
  _$AR(e = this._$AA.nextSibling, i) {
    var s;
    for ((s = this._$AP) == null ? void 0 : s.call(this, !1, !0, i); e !== this._$AB; ) {
      const r = e.nextSibling;
      e.remove(), e = r;
    }
  }
  setConnected(e) {
    var i;
    this._$AM === void 0 && (this._$Cv = e, (i = this._$AP) == null || i.call(this, e));
  }
}
class Ee {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, i, s, r, n) {
    this.type = 1, this._$AH = u, this._$AN = void 0, this.element = e, this.name = i, this._$AM = r, this.options = n, s.length > 2 || s[0] !== "" || s[1] !== "" ? (this._$AH = Array(s.length - 1).fill(new String()), this.strings = s) : this._$AH = u;
  }
  _$AI(e, i = this, s, r) {
    const n = this.strings;
    let o = !1;
    if (n === void 0) e = de(this, e, i, 0), o = !_e(e) || e !== this._$AH && e !== ce, o && (this._$AH = e);
    else {
      const a = e;
      let l, d;
      for (e = n[0], l = 0; l < n.length - 1; l++) d = de(this, a[s + l], i, l), d === ce && (d = this._$AH[l]), o || (o = !_e(d) || d !== this._$AH[l]), d === u ? e = u : e !== u && (e += (d ?? "") + n[l + 1]), this._$AH[l] = d;
    }
    o && !r && this.j(e);
  }
  j(e) {
    e === u ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class ri extends Ee {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === u ? void 0 : e;
  }
}
class ni extends Ee {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== u);
  }
}
class oi extends Ee {
  constructor(e, i, s, r, n) {
    super(e, i, s, r, n), this.type = 5;
  }
  _$AI(e, i = this) {
    if ((e = de(this, e, i, 0) ?? u) === ce) return;
    const s = this._$AH, r = e === u && s !== u || e.capture !== s.capture || e.once !== s.once || e.passive !== s.passive, n = e !== u && (s === u || r);
    r && this.element.removeEventListener(this.name, this, s), n && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    var i;
    typeof this._$AH == "function" ? this._$AH.call(((i = this.options) == null ? void 0 : i.host) ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class ai {
  constructor(e, i, s) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = i, this.options = s;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    de(this, e);
  }
}
const Re = ge.litHtmlPolyfillSupport;
Re == null || Re(fe, be), (ge.litHtmlVersions ?? (ge.litHtmlVersions = [])).push("3.3.1");
const li = (t, e, i) => {
  const s = (i == null ? void 0 : i.renderBefore) ?? e;
  let r = s._$litPart$;
  if (r === void 0) {
    const n = (i == null ? void 0 : i.renderBefore) ?? null;
    s._$litPart$ = r = new be(e.insertBefore(me(), n), n, void 0, i ?? {});
  }
  return r._$AI(t), r;
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const Q = globalThis;
class N extends ae {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    var i;
    const e = super.createRenderRoot();
    return (i = this.renderOptions).renderBefore ?? (i.renderBefore = e.firstChild), e;
  }
  update(e) {
    const i = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = li(i, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    var e;
    super.connectedCallback(), (e = this._$Do) == null || e.setConnected(!0);
  }
  disconnectedCallback() {
    var e;
    super.disconnectedCallback(), (e = this._$Do) == null || e.setConnected(!1);
  }
  render() {
    return ce;
  }
}
var Dt;
N._$litElement$ = !0, N.finalized = !0, (Dt = Q.litElementHydrateSupport) == null || Dt.call(Q, { LitElement: N });
const je = Q.litElementPolyfillSupport;
je == null || je({ LitElement: N });
(Q.litElementVersions ?? (Q.litElementVersions = [])).push("4.2.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const J = (t) => (e, i) => {
  i !== void 0 ? i.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ci = { attribute: !0, type: String, converter: Me, reflect: !1, hasChanged: Xe }, di = (t = ci, e, i) => {
  const { kind: s, metadata: r } = i;
  let n = globalThis.litPropertyMetadata.get(r);
  if (n === void 0 && globalThis.litPropertyMetadata.set(r, n = /* @__PURE__ */ new Map()), s === "setter" && ((t = Object.create(t)).wrapped = !0), n.set(i.name, t), s === "accessor") {
    const { name: o } = i;
    return { set(a) {
      const l = e.get.call(this);
      e.set.call(this, a), this.requestUpdate(o, l, t);
    }, init(a) {
      return a !== void 0 && this.C(o, void 0, t, a), a;
    } };
  }
  if (s === "setter") {
    const { name: o } = i;
    return function(a) {
      const l = this[o];
      e.call(this, a), this.requestUpdate(o, l, t);
    };
  }
  throw Error("Unsupported decorator location: " + s);
};
function _(t) {
  return (e, i) => typeof i == "object" ? di(t, e, i) : ((s, r, n) => {
    const o = r.hasOwnProperty(n);
    return r.constructor.createProperty(n, s), o ? Object.getOwnPropertyDescriptor(r, n) : void 0;
  })(t, e, i);
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function m(t) {
  return _({ ...t, state: !0, attribute: !1 });
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const hi = (t, e, i) => (i.configurable = !0, i.enumerable = !0, Reflect.decorate && typeof e != "object" && Object.defineProperty(t, e, i), i);
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function pi(t, e) {
  return (i, s, r) => {
    const n = (o) => {
      var a;
      return ((a = o.renderRoot) == null ? void 0 : a.querySelector(t)) ?? null;
    };
    return hi(i, s, { get() {
      return n(this);
    } });
  };
}
class ui {
  constructor(e) {
    this.hass = e;
  }
  send(e) {
    return this.hass().connection.sendMessagePromise(e);
  }
  config() {
    return this.send({ type: "geekmagic/config" });
  }
  async views() {
    return (await this.send({ type: "geekmagic/views/list" })).views;
  }
  async devices() {
    return (await this.send({ type: "geekmagic/devices/list" })).devices;
  }
  async createView(e) {
    return (await this.send({
      type: "geekmagic/views/create",
      name: e,
      layout: "grid_2x2",
      theme: "watchos",
      widgets: []
    })).view;
  }
  updateView(e) {
    return this.send({
      type: "geekmagic/views/update",
      view_id: e.id,
      name: e.name,
      layout: e.layout,
      theme: e.theme,
      widgets: e.widgets,
      custom_slots: e.layout === "custom" ? e.custom_slots ?? null : null
    });
  }
  deleteView(e) {
    return this.send({ type: "geekmagic/views/delete", view_id: e });
  }
  async duplicateView(e) {
    return (await this.send({ type: "geekmagic/views/duplicate", view_id: e })).view;
  }
  assignViews(e, i) {
    return this.send({
      type: "geekmagic/devices/assign_views",
      entry_id: e,
      view_ids: i
    });
  }
  /** Include a view in View Cycling (``cycle``) or skip it. */
  setViewCycling(e, i, s) {
    return this.send({
      type: "geekmagic/devices/set_view_cycling",
      entry_id: e,
      view_id: i,
      cycle: s
    });
  }
  /** Set per-display slot overrides (entity_id / label) for one assigned view. */
  setViewOverrides(e, i, s) {
    return this.send({
      type: "geekmagic/devices/set_view_overrides",
      entry_id: e,
      view_id: i,
      overrides: s
    });
  }
  showView(e, i) {
    return this.send({ type: "geekmagic/devices/show_view", entry_id: e, view_id: i });
  }
  /**
   * The view as the device shows it; ``animate`` plays an animated view (a
   * GIF). ``problems`` also says what is wrong with each cell: for the
   * editor's preview only, as the checks lay HTML cells out again.
   */
  render(e, {
    animate: i = !1,
    problems: s = !1,
    entryId: r,
    overrides: n
  } = {}) {
    return this.send({
      type: "geekmagic/preview/render",
      view_config: {
        layout: e.layout,
        theme: e.theme,
        widgets: e.widgets,
        ...e.layout === "custom" && e.custom_slots ? { custom_slots: e.custom_slots } : {}
      },
      ...i ? { animate: !0 } : {},
      ...s ? { problems: !0 } : {},
      ...r ? { entry_id: r } : {},
      ...n && Object.keys(n).length ? { overrides: n } : {}
    });
  }
  callService(e, i, s) {
    return this.hass().callService(e, i, s);
  }
}
async function Be(t, e, i) {
  const s = [...t], r = Array.from({ length: Math.min(e, s.length) }, async () => {
    for (; s.length; ) await i(s.shift());
  });
  await Promise.all(r);
}
const We = (t) => `data:image/png;base64,${t}`, gt = (t) => `data:${t.content_type};base64,${t.image}`;
class gi {
  constructor(e, i, s = 250) {
    this.fetch = e, this.onChange = i, this.delay = s, this.seq = 0, this.state = { result: null, loading: !1, error: null };
  }
  /** Request a render after the debounce delay (cancels a pending one). */
  request(e) {
    clearTimeout(this.timer), this.timer = setTimeout(() => {
      this.timer = void 0, this.run(e);
    }, this.delay);
  }
  /** Render now, skipping the debounce. */
  now(e) {
    return clearTimeout(this.timer), this.timer = void 0, this.run(e);
  }
  /**
   * Re-render in the background (live data moved on): no loading state, and
   * a failure keeps the current image silently. Skipped while a render is
   * due or running, which will be at least as fresh.
   */
  async refresh(e) {
    if (this.timer !== void 0 || this.state.loading) return;
    const i = ++this.seq;
    try {
      const s = await this.fetch(e);
      i === this.seq && this.set({ result: s, error: null });
    } catch {
    }
  }
  dispose() {
    clearTimeout(this.timer), this.seq += 1;
  }
  set(e) {
    this.state = { ...this.state, ...e }, this.onChange(this.state);
  }
  async run(e) {
    const i = ++this.seq;
    this.set({ loading: !0 });
    try {
      const s = await this.fetch(e);
      if (i !== this.seq) return;
      this.set({ result: s, loading: !1, error: null });
    } catch (s) {
      if (i !== this.seq) return;
      this.set({ loading: !1, error: L(s) });
    }
  }
}
function L(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
function U(t, e) {
  t.dispatchEvent(
    new CustomEvent("hass-notification", { detail: { message: e }, bubbles: !0, composed: !0 })
  );
}
function Ae(t) {
  return JSON.parse(JSON.stringify(t));
}
function ee(t, e) {
  return t.widgets.find((i) => i.slot === e);
}
function Fe(t, e, i) {
  const r = ee(t, e) ? t.widgets.map((n) => n.slot === e ? { ...n, ...i, slot: e } : n) : [...t.widgets, { type: "", ...i, slot: e }];
  return { ...t, widgets: r };
}
function vi(t, e, i, s = {}) {
  const r = ee(t, e), n = { slot: e, type: i, options: { ...s } };
  r != null && r.entity_id && (n.entity_id = r.entity_id), r != null && r.label && (n.label = r.label), r != null && r.color && (n.color = r.color);
  const o = r ? t.widgets.map((a) => a.slot === e ? n : a) : [...t.widgets, n];
  return { ...t, widgets: o };
}
function mi(t, e, i, s) {
  const r = ee(t, e), n = { ...(r == null ? void 0 : r.options) ?? {} };
  return s === void 0 ? delete n[i] : n[i] = s, Fe(t, e, { options: n });
}
function _i(t, e, i) {
  if (e === i) return t;
  const s = t.widgets.map(
    (r) => r.slot === e ? { ...r, slot: i } : r.slot === i ? { ...r, slot: e } : r
  );
  return { ...t, widgets: s };
}
function fi(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot !== e) };
}
function yi(t, e) {
  return t.widgets.filter((i) => i.slot >= e && i.type);
}
function bi(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot < e) };
}
function $i(t, e) {
  return t.widgets.filter((i) => i.type && i.slot < e).length;
}
function V(t, e, i = `${e}s`) {
  return `${t} ${t === 1 ? e : i}`;
}
function vt(t) {
  return `${Math.ceil(t / 1024)} KB`;
}
function Ge(t, e) {
  var i;
  return ((i = t == null ? void 0 : t.layout_types[e]) == null ? void 0 : i.slots) ?? 4;
}
function xi(t, e) {
  var o, a;
  const i = e.layout === "custom" ? "Custom" : ((o = t == null ? void 0 : t.layout_types[e.layout]) == null ? void 0 : o.name) ?? e.layout, s = (t == null ? void 0 : t.themes[e.theme]) ?? e.theme, r = e.layout === "custom" && ((a = e.custom_slots) != null && a.length) ? e.custom_slots.length : Ge(t, e.layout), n = $i(e, r);
  return `${i} · ${s} · ${V(n, "widget")}`;
}
function wi(t, e, i) {
  return t.label ? t.label : t.entity_id ? e(t.entity_id) ?? t.entity_id : i;
}
function ki(t) {
  const e = [5, 10, 15, 30, 60, 120, 300];
  return (e.includes(t) || t <= 0 ? e : [...e, t].sort((s, r) => s - r)).map((s) => ({ value: s, label: Pt(s) }));
}
function Pt(t) {
  return t < 60 ? `${t} s` : t % 60 === 0 ? `${t / 60} min` : `${Math.floor(t / 60)} min ${t % 60} s`;
}
function Si(t, e) {
  if (!t) return null;
  const i = t.includes("?") ? "&" : "?";
  return e ? `${t}${i}v=${encodeURIComponent(e)}` : t;
}
function Di(t, e = "New view") {
  const i = new Set(t.map((r) => r.name));
  if (!i.has(e)) return e;
  let s = 2;
  for (; i.has(`${e} ${s}`); ) s += 1;
  return `${e} ${s}`;
}
const $e = B`
  :host {
    --gm-radius: var(--ha-card-border-radius, 12px);
    --gm-bezel: #121212;
    --gm-gap: 16px;
    --gm-muted: var(--secondary-text-color);
    --gm-tint: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
    font-family: var(--ha-font-family-body, Roboto, sans-serif);
  }

  * {
    box-sizing: border-box;
  }

  h1,
  h2,
  h3,
  p {
    margin: 0;
  }

  .muted {
    color: var(--gm-muted);
  }

  .section-title {
    display: flex;
    align-items: baseline;
    gap: 8px;
    font-size: 20px;
    font-weight: 400;
    line-height: 28px;
    color: var(--primary-text-color);
    margin: 0 0 12px;
  }

  .section-title .count {
    font-size: 14px;
    color: var(--gm-muted);
  }

  .icon-badge {
    --size: 40px;
    flex: none;
    width: var(--size);
    height: var(--size);
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #fff;
    background: var(--badge-color, var(--primary-color));
    --mdc-icon-size: calc(var(--size) * 0.55);
  }

  .skeleton {
    background: linear-gradient(
      100deg,
      var(--secondary-background-color) 30%,
      var(--divider-color) 50%,
      var(--secondary-background-color) 70%
    );
    background-size: 300% 100%;
    animation: shimmer 1.4s ease-in-out infinite;
  }

  @keyframes shimmer {
    from {
      background-position: 100% 0;
    }
    to {
      background-position: 0 0;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .skeleton {
      animation: none;
    }
  }

  /* Zero specificity: component classes restyle these freely. */
  :where(button.reset) {
    font: inherit;
    color: inherit;
    background: none;
    border: 0;
    padding: 0;
    margin: 0;
    cursor: pointer;
    text-align: inherit;
  }

  :where(button.reset):focus-visible,
  .focus-ring:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 2px;
  }

  .row {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .grow {
    flex: 1;
    min-width: 0;
  }

  .ellipsis {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
`, mt = {
  values: "#0a84ff",
  home: "#30a14e",
  time: "#ff9f0a",
  history: "#8e5cf6",
  pictures: "#e0436b",
  custom: "#5f6b7a"
}, Ai = {
  values: "Values",
  home: "Home",
  time: "Time & weather",
  history: "History",
  pictures: "Pictures",
  custom: "Custom"
}, z = {
  back: "M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",
  dots: "M12,16A2,2 0 0,1 14,18A2,2 0 0,1 12,20A2,2 0 0,1 10,18A2,2 0 0,1 12,16M12,10A2,2 0 0,1 14,12A2,2 0 0,1 12,14A2,2 0 0,1 10,12A2,2 0 0,1 12,10M12,4A2,2 0 0,1 14,6A2,2 0 0,1 12,8A2,2 0 0,1 10,6A2,2 0 0,1 12,4Z",
  prev: "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z",
  next: "M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z",
  plus: "M19,13H13V19H11V13H5V11H11V5H13V11H19V13Z",
  close: "M19,6.41L17.59,5L12,10.59L6.41,5L5,6.41L10.59,12L5,17.59L6.41,19L12,13.41L17.59,19L19,17.59L13.41,12L19,6.41Z",
  up: "M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z",
  down: "M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z",
  delete: "M19,4H15.5L14.5,3H9.5L8.5,4H5V6H19M6,19A2,2 0 0,0 8,21H16A2,2 0 0,0 18,19V7H6V19Z",
  play: "M8,5.14V19.14L19,12.14L8,5.14Z"
};
function Oi(t, e = 1500) {
  const s = 6e4 - t % 6e4 + e;
  return s > 6e4 ? s - 6e4 : s;
}
function Tt(t, e = 1500) {
  let i;
  const s = () => {
    i = setTimeout(() => {
      s(), t();
    }, Oi(Date.now(), e));
  };
  return s(), () => clearTimeout(i);
}
const _t = "Settings → Devices & services";
function Lt(t) {
  const e = t.state ?? "loaded";
  return e === "loaded" ? t.online ? { kind: "online", live: !0, label: "Online" } : { kind: "offline", live: !0, label: "Offline" } : t.disabled ? {
    kind: "disabled",
    live: !1,
    label: "Disabled",
    title: "This display is disabled",
    hint: `Enable it in ${_t} to show your views on it again.`,
    alert: "info"
  } : e === "setup_retry" ? {
    kind: "retrying",
    live: !1,
    label: "Not connected",
    title: `Can't reach the display at ${t.host}`,
    hint: "Home Assistant keeps retrying on its own. Check that the display is powered on and reachable on your network.",
    alert: "warning"
  } : e === "setup_in_progress" || e === "unload_in_progress" ? {
    kind: "starting",
    live: !1,
    label: "Connecting",
    title: "Connecting to the display…",
    alert: "info"
  } : {
    kind: "failed",
    live: !1,
    label: "Not loaded",
    title: "Home Assistant couldn't set up this display",
    hint: `Check the Home Assistant logs, then reload it from ${_t}.`,
    alert: "error"
  };
}
function Mi(t) {
  return t.some((e) => {
    const i = Lt(e).kind;
    return i === "retrying" || i === "starting";
  });
}
function ye(t, e, i) {
  const s = e + i;
  if (e < 0 || e >= t.length || s < 0 || s >= t.length)
    return t;
  const r = [...t], [n] = r.splice(e, 1);
  return r.splice(s, 0, n), r;
}
function Ci(t, e, i) {
  return ye(t, e, i - e);
}
function Ei(t, e) {
  return [...t, ...e.filter((i) => !t.includes(i))];
}
function zi(t, e) {
  return t.filter((i) => i !== e);
}
function Nt(t, e = []) {
  return t.filter((i) => !e.includes(i));
}
function ft(t, e, i, s = []) {
  const r = Nt(t, s), n = e ? t.indexOf(e) : -1;
  if (n < 0) {
    const o = r.length ? r : t;
    return o.length ? o[i === 1 ? 0 : o.length - 1] : null;
  }
  for (let o = 1; o < t.length; o++) {
    const a = t[(n + i * o + t.length * o) % t.length];
    if (!s.includes(a)) return a;
  }
  return e;
}
function et(t, e) {
  if (t.value !== void 0 && t.value !== null)
    return t.value;
  if (t.index !== void 0 && t.index !== null)
    return e[t.index];
}
var Pi = Object.defineProperty, Ti = Object.getOwnPropertyDescriptor, ze = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ti(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && Pi(e, i, r), r;
};
let he = class extends N {
  constructor() {
    super(...arguments), this.heading = "", this.open = !1;
  }
  updated(t) {
    t.has("open") && (this.open && !this._dialog.open && this._dialog.showModal(), !this.open && this._dialog.open && this._dialog.close());
  }
  _cancel(t) {
    t.preventDefault(), this.dispatchEvent(new CustomEvent("cancel"));
  }
  _backdrop(t) {
    t.target === this._dialog && this._cancel(t);
  }
  render() {
    return c`
      <dialog
        aria-labelledby="heading"
        @cancel=${this._cancel}
        @click=${this._backdrop}
      >
        <div class="surface">
          <h2 id="heading">${this.heading}</h2>
          <div class="body"><slot></slot></div>
          <div class="actions"><slot name="actions"></slot></div>
        </div>
      </dialog>
    `;
  }
};
he.styles = B`
    dialog {
      padding: 0;
      border: 0;
      border-radius: 28px;
      background: var(--ha-dialog-surface-background, var(--card-background-color));
      color: var(--primary-text-color);
      width: min(440px, calc(100vw - 32px));
      box-shadow: 0 12px 40px rgba(0, 0, 0, 0.3);
    }
    dialog::backdrop {
      background: rgba(0, 0, 0, 0.45);
    }
    .surface {
      padding: 24px;
    }
    h2 {
      margin: 0 0 12px;
      font-size: 22px;
      font-weight: 400;
      line-height: 28px;
    }
    .body {
      color: var(--secondary-text-color);
      font-size: 14px;
      line-height: 20px;
    }
    .actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
      margin-top: 24px;
    }
  `;
ze([
  _()
], he.prototype, "heading", 2);
ze([
  _({ type: Boolean, reflect: !0 })
], he.prototype, "open", 2);
ze([
  pi("dialog")
], he.prototype, "_dialog", 2);
he = ze([
  J("gm-dialog")
], he);
const Li = 8;
function Ni(t, e, i, s = Li) {
  const r = Math.max(s, i.width - t.right), n = Math.max(0, i.height - t.bottom - s), o = Math.max(0, t.top - s);
  return e <= n || n >= o ? { top: t.bottom, right: r, maxHeight: n } : { bottom: i.height - t.top, right: r, maxHeight: o };
}
var Hi = Object.defineProperty, Ri = Object.getOwnPropertyDescriptor, xe = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ri(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && Hi(e, i, r), r;
};
let ie = class extends N {
  constructor() {
    super(...arguments), this.items = [], this.label = "More actions", this._open = !1, this._at = { top: 0, right: 0, maxHeight: 0 }, this._outside = (t) => {
      t.composedPath().includes(this) || (this._open = !1);
    }, this._keys = (t) => {
      t.key === "Escape" && (this._open = !1);
    }, this._listening = !1, this._close = () => {
      this._open = !1;
    }, this._scrollAway = (t) => {
      this._open && !t.composedPath().some((e) => e instanceof HTMLElement && e.classList.contains("menu")) && (this._open = !1);
    };
  }
  /**
   * The menu is closed most of the time: it must not have a hand on the
   * document while it does, so the listeners ride with ``_open``.
   */
  _listen(t) {
    t !== this._listening && (this._listening = t, t ? (document.addEventListener("click", this._outside, !0), document.addEventListener("keydown", this._keys), window.addEventListener("resize", this._close), document.addEventListener("wheel", this._scrollAway, { passive: !0, capture: !0 }), document.addEventListener("touchmove", this._scrollAway, { passive: !0, capture: !0 })) : (document.removeEventListener("click", this._outside, !0), document.removeEventListener("keydown", this._keys), window.removeEventListener("resize", this._close), document.removeEventListener("wheel", this._scrollAway, !0), document.removeEventListener("touchmove", this._scrollAway, !0)));
  }
  disconnectedCallback() {
    this._listen(!1), this._open = !1, super.disconnectedCallback();
  }
  updated(t) {
    var e;
    if (t.has("_open") && this._listen(this._open), t.has("_open") && this._open) {
      const i = this.renderRoot.querySelector(".menu");
      if (i) {
        const s = { width: window.innerWidth, height: window.innerHeight };
        this._at = Ni(this.getBoundingClientRect(), i.scrollHeight, s);
      }
      (e = this.renderRoot.querySelector("[role=menuitem]:not([disabled])")) == null || e.focus();
    }
  }
  _toggle(t) {
    t.stopPropagation(), this._open = !this._open;
  }
  _menuStyle() {
    const { top: t, bottom: e, right: i, maxHeight: s } = this._at;
    return `${e === void 0 ? `top:${t}px` : `bottom:${e}px`};right:${i}px;max-height:${s}px`;
  }
  _pick(t, e) {
    t.stopPropagation(), !e.disabled && (this._open = !1, this.dispatchEvent(new CustomEvent("action", { detail: e.key })));
  }
  render() {
    return c`
      <ha-icon-button
        .path=${z.dots}
        .label=${this.label}
        aria-haspopup="menu"
        aria-expanded=${this._open ? "true" : "false"}
        @click=${this._toggle}
      ></ha-icon-button>
      ${this._open ? c`<div
            class="menu"
            role="menu"
            style=${this._menuStyle()}
            @click=${(t) => t.stopPropagation()}
          >
            ${this.items.map(
      (t) => c`<button
                role="menuitem"
                class=${t.danger ? "danger" : ""}
                ?disabled=${t.disabled}
                @click=${(e) => this._pick(e, t)}
              >
                ${t.icon ? c`<ha-icon .icon=${t.icon}></ha-icon>` : u}
                <span>${t.label}</span>
              </button>`
    )}
          </div>` : u}
    `;
  }
};
ie.styles = B`
    :host {
      position: relative;
      display: inline-block;
    }
    .menu {
      position: fixed;
      z-index: 10;
      overflow: auto;
      min-width: 200px;
      padding: 4px 0;
      border-radius: 12px;
      background: var(--card-background-color);
      box-shadow: 0 6px 24px rgba(0, 0, 0, 0.22);
      border: 1px solid var(--divider-color);
    }
    button {
      display: flex;
      align-items: center;
      gap: 12px;
      width: 100%;
      padding: 10px 16px;
      font: inherit;
      font-size: 14px;
      text-align: left;
      color: var(--primary-text-color);
      background: none;
      border: 0;
      cursor: pointer;
      --mdc-icon-size: 20px;
    }
    button:hover:not([disabled]),
    button:focus-visible {
      background: var(--secondary-background-color);
      outline: none;
    }
    button[disabled] {
      color: var(--disabled-text-color);
      cursor: default;
    }
    button.danger {
      color: var(--error-color);
    }
    ha-icon {
      color: var(--secondary-text-color);
    }
    button.danger ha-icon {
      color: inherit;
    }
  `;
xe([
  _({ attribute: !1 })
], ie.prototype, "items", 2);
xe([
  _()
], ie.prototype, "label", 2);
xe([
  m()
], ie.prototype, "_open", 2);
xe([
  m()
], ie.prototype, "_at", 2);
ie = xe([
  J("gm-menu")
], ie);
var ji = Object.defineProperty, Ii = Object.getOwnPropertyDescriptor, re = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ii(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && ji(e, i, r), r;
};
let q = class extends N {
  constructor() {
    super(...arguments), this.src = null, this.alt = "", this.size = 240, this.imgClass = "", this.busy = !1, this.dim = !1;
  }
  render() {
    const t = this.size >= 480;
    return c`
      <div class="bezel" style="--size: ${this.size}px">
        <div class="screen">
          ${this.src ? c`<img
                class=${this.imgClass}
                src=${this.src}
                alt=${this.alt}
                draggable="false"
                style=${t ? "image-rendering: pixelated" : ""}
              />` : c`<div class="empty"><slot name="empty"></slot></div>`}
          <div class="overlay"><slot></slot></div>
          ${this.busy ? c`<div class="progress"></div>` : u}
        </div>
      </div>
    `;
  }
};
q.styles = B`
    :host {
      display: inline-block;
    }
    .bezel {
      --pad: max(6px, calc(var(--size) * 0.045));
      padding: var(--pad);
      border-radius: calc(var(--pad) * 1.15);
      background: var(--gm-bezel, #121212);
      box-shadow:
        0 0 0 1px var(--divider-color),
        0 1px 2px rgba(0, 0, 0, 0.2),
        0 8px 24px rgba(0, 0, 0, 0.12);
    }
    .screen {
      position: relative;
      width: var(--size);
      height: var(--size);
      overflow: hidden;
      border-radius: 2px;
      background: #000;
    }
    img {
      display: block;
      width: 100%;
      height: 100%;
      transition: opacity 0.2s;
    }
    :host([dim]) img {
      opacity: 0.45;
    }
    .empty {
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 8px;
      padding: 12px;
      text-align: center;
      color: rgba(255, 255, 255, 0.7);
      font-size: 13px;
    }
    .overlay {
      position: absolute;
      inset: 0;
    }
    .progress {
      position: absolute;
      left: 0;
      right: 0;
      top: 0;
      height: 3px;
      background: linear-gradient(90deg, transparent, var(--primary-color), transparent);
      background-size: 50% 100%;
      background-repeat: no-repeat;
      animation: sweep 1s linear infinite;
      animation-delay: 0.4s;
      opacity: 0;
      animation-fill-mode: both;
    }
    @keyframes sweep {
      from {
        background-position: -50% 0;
        opacity: 1;
      }
      to {
        background-position: 150% 0;
        opacity: 1;
      }
    }
  `;
re([
  _()
], q.prototype, "src", 2);
re([
  _()
], q.prototype, "alt", 2);
re([
  _({ type: Number })
], q.prototype, "size", 2);
re([
  _({ attribute: "img-class" })
], q.prototype, "imgClass", 2);
re([
  _({ type: Boolean, reflect: !0 })
], q.prototype, "busy", 2);
re([
  _({ type: Boolean, reflect: !0 })
], q.prototype, "dim", 2);
q = re([
  J("gm-screen")
], q);
var Ui = Object.defineProperty, Vi = Object.getOwnPropertyDescriptor, H = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Vi(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && Ui(e, i, r), r;
};
let P = class extends N {
  constructor() {
    super(...arguments), this.views = [], this.thumbs = /* @__PURE__ */ new Map(), this.narrow = !1, this._rotation = [], this._skipped = [], this._addOpen = !1, this._adding = /* @__PURE__ */ new Set(), this._brightness = null;
  }
  willUpdate(t) {
    t.has("device") && (this._rotation = [...this.device.assigned_views], this._skipped = [...this.device.skipped_views ?? []]);
  }
  // ---- entity helpers --------------------------------------------------------
  _state(t) {
    var i;
    const e = (i = this.device.entities) == null ? void 0 : i[t];
    return e ? this.hass.states[e] : void 0;
  }
  _changed() {
    this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: !0, composed: !0 }));
  }
  async _service(t, e, i, s) {
    try {
      await this.api.callService(t, e, i);
    } catch (r) {
      U(this, `Couldn't ${s}: ${L(r)}`);
    }
    this._changed();
  }
  // ---- actions -------------------------------------------------------------------
  async _show(t) {
    if (t) {
      try {
        await this.api.showView(this.device.entry_id, t);
      } catch (e) {
        U(this, `Couldn't show that view: ${L(e)}`);
      }
      this._changed();
    }
  }
  async _setRotation(t, e) {
    const i = this._rotation;
    this._rotation = t;
    try {
      await this.api.assignViews(this.device.entry_id, t);
    } catch (s) {
      this._rotation = i, U(this, `Couldn't ${e}: ${L(s)}`);
    }
    this._changed();
  }
  async _setCycling(t, e) {
    const i = this._skipped;
    this._skipped = e ? i.filter((s) => s !== t) : [...i, t];
    try {
      this._skipped = (await this.api.setViewCycling(this.device.entry_id, t, e)).skipped_views;
    } catch (s) {
      this._skipped = i, U(this, `Couldn't ${e ? "include" : "skip"} the view: ${L(s)}`);
    }
    this._changed();
  }
  _thumbAction(t, e, i) {
    switch (i) {
      case "show":
        this._show(t);
        break;
      case "edit":
        this.dispatchEvent(new CustomEvent("edit-view", { detail: t, bubbles: !0, composed: !0 }));
        break;
      case "customize":
        this.dispatchEvent(
          new CustomEvent("customize-view", {
            detail: { viewId: t, entryId: this.device.entry_id },
            bubbles: !0,
            composed: !0
          })
        );
        break;
      case "earlier":
        this._setRotation(ye(this._rotation, e, -1), "reorder the rotation");
        break;
      case "later":
        this._setRotation(ye(this._rotation, e, 1), "reorder the rotation");
        break;
      case "remove":
        this._setRotation(zi(this._rotation, t), "remove the view");
        break;
      case "skip":
        this._setCycling(t, !1);
        break;
      case "cycle":
        this._setCycling(t, !0);
        break;
    }
  }
  // ---- render --------------------------------------------------------------------
  render() {
    const t = this.device, e = Lt(t), i = this._state("preview"), s = this._state("active"), r = (s == null ? void 0 : s.state) === "off", n = t.display_mode === "builtin", o = i && i.state !== "unavailable" ? Si(i.attributes.entity_picture, i.state) : null, a = o && this.hass.hassUrl ? this.hass.hassUrl(o) : o, l = this.views.find((d) => d.id === t.current_view_id);
    return c`
      <ha-card outlined>
        <div class="top ${this.narrow ? "narrow" : ""}">
          <gm-screen
            .src=${a}
            .size=${this.narrow ? 200 : 184}
            alt="${t.name}'s screen"
            ?dim=${!t.online || r}
          >
            <div slot="empty" class="screen-empty">
              ${t.online ? c`<ha-spinner size="s"></ha-spinner><span>Waiting for the first frame</span>` : c`<ha-icon icon=${e.kind === "disabled" ? "mdi:monitor-off" : "mdi:lan-disconnect"}></ha-icon
                    ><span>${e.label}</span>`}
            </div>
            ${r ? c`<div class="screen-badge"><ha-icon icon="mdi:pause"></ha-icon></div>` : u}
          </gm-screen>
          <div class="info">
            <div class="name-row">
              <h2 class="ellipsis">${t.name}</h2>
              <span class="status ${e.kind}">
                <span class="led"></span>${e.label}
              </span>
              ${t.device_id ? c`<a
                    class="device-link focus-ring"
                    href="/config/devices/device/${t.device_id}"
                    title="Device info &amp; entities"
                    aria-label="Open ${t.name} device page"
                  >
                    <ha-icon icon="mdi:cog-outline"></ha-icon>
                    <span>Device</span>
                  </a>` : u}
            </div>
            <a class="host" href="http://${t.host}" target="_blank" rel="noopener noreferrer">${t.host}</a>

            ${e.live ? t.online ? r ? c`<div class="now">
                    <span class="now-label">Paused</span>
                    <ha-button size="s" appearance="filled" @click=${() => this._service("switch", "turn_on", { entity_id: s.entity_id }, "resume")}>Resume</ha-button>
                  </div>` : n ? c`<div class="now">
                      <ha-icon icon="mdi:television-classic"></ha-icon>
                      <span class="now-label">Built-in: <strong>${t.builtin_mode ?? "firmware screen"}</strong></span>
                      ${this._rotation.length ? c`<ha-button size="s" appearance="filled" @click=${() => this._show(Nt(this._rotation, this._skipped)[0] ?? this._rotation[0])}>Show my views</ha-button>` : u}
                    </div>` : c`<div class="now">
                      <span class="now-label">Now showing</span>
                      <strong class="ellipsis now-view">${(l == null ? void 0 : l.name) ?? (this._rotation.length ? "—" : "Welcome screen")}</strong>
                      ${this._rotation.length > 1 ? c`<span class="stepper">
                            <ha-icon-button .path=${z.prev} label="Previous view" @click=${() => this._show(ft(this._rotation, t.current_view_id ?? null, -1, this._skipped))}></ha-icon-button>
                            <ha-icon-button .path=${z.next} label="Next view" @click=${() => this._show(ft(this._rotation, t.current_view_id ?? null, 1, this._skipped))}></ha-icon-button>
                          </span>` : u}
                    </div>` : c`<ha-alert alert-type="warning">Can't reach the display at ${t.host}.</ha-alert>` : this._renderNotLoaded(e)}
            ${e.live ? this._renderControls(!t.online) : u}
          </div>
        </div>
        ${this._renderRotation(e.live)}
      </ha-card>
      ${this._addOpen ? this._renderAddDialog() : u}
    `;
  }
  _renderNotLoaded(t) {
    const e = this.device.reason;
    return c`<ha-alert class="not-loaded" alert-type=${t.alert ?? "warning"} title=${t.title ?? ""}>
      ${e ? c`<div class="reason">${e}</div>` : u}
      ${t.hint ? c`<div>${t.hint}</div>` : u}
    </ha-alert>`;
  }
  _renderControls(t) {
    const e = this._state("brightness"), i = this._state("view_cycling"), s = this._state("cycle_interval"), r = this._brightness ?? Number((e == null ? void 0 : e.state) ?? NaN), n = Number((s == null ? void 0 : s.state) ?? NaN), o = ki(Number.isFinite(n) ? n : 30);
    return c`<div class="controls">
      ${e && Number.isFinite(r) ? c`<div class="control">
            <ha-icon icon="mdi:brightness-6" title="Brightness"></ha-icon>
            <ha-slider
              class="grow"
              min="0"
              max="100"
              step="1"
              .value=${r}
              ?disabled=${t}
              aria-label="Brightness"
              @input=${(a) => this._brightness = Number(a.target.value)}
              @change=${async (a) => {
      const l = Number(a.target.value);
      await this._service("number", "set_value", { entity_id: e.entity_id, value: l }, "set the brightness"), this._brightness = null;
    }}
            ></ha-slider>
            <span class="value">${Math.round(r)}%</span>
          </div>` : u}
      ${i && this._rotation.length > 1 ? c`<div class="control">
            <ha-icon icon="mdi:rotate-right" title="Rotate views"></ha-icon>
            <label class="grow switch-label" for="cycle-${this.device.entry_id}">Rotate views</label>
            ${i.state === "on" && s && Number.isFinite(n) ? c`<ha-select
                  class="interval"
                  label="Every"
                  .value=${String(n)}
                  .options=${o.map((a) => ({ value: String(a.value), label: a.label }))}
                  ?disabled=${t}
                  @selected=${(a) => {
      const l = et(a.detail, o.map((d) => String(d.value)));
      l && Number(l) !== n && this._service("number", "set_value", { entity_id: s.entity_id, value: Number(l) }, "change the interval");
    }}
                  @closed=${(a) => a.stopPropagation()}
                >
                  ${o.map((a) => c`<mwc-list-item value=${String(a.value)}>${a.label}</mwc-list-item>`)}
                </ha-select>` : u}
            <ha-switch
              id="cycle-${this.device.entry_id}"
              .checked=${i.state === "on"}
              ?disabled=${t}
              @change=${(a) => this._service("switch", a.target.checked ? "turn_on" : "turn_off", { entity_id: i.entity_id }, "change rotation")}
            ></ha-switch>
          </div>` : u}
    </div>`;
  }
  /** ``live``: the display runs, so a view can be shown now. */
  _renderRotation(t) {
    var a, l;
    const e = new Map(this.views.map((d) => [d.id, d])), i = this._rotation.filter((d) => e.has(d)), s = ((a = this._state("view_cycling")) == null ? void 0 : a.state) === "on", r = this.views.filter((d) => !this._rotation.includes(d.id)), n = this.device.display_mode === "builtin" ? null : this.device.current_view_id, o = i.filter((d) => this._skipped.includes(d)).length;
    return c`<div class="rotation">
      <div class="rotation-head">
        <span class="caption">Rotation</span>
        <span class="muted">${V(i.length, "view")}${o ? ` · ${o} skipped` : ""}</span>
        ${t ? i.length > 1 && !s ? c`<span class="muted hint">Rotation is off: tap a view to show it.</span>` : i.length > 1 ? c`<span class="muted hint">Every ${Pt(Number(((l = this._state("cycle_interval")) == null ? void 0 : l.state) ?? 0))}</span>` : u : c`<span class="muted hint">Changes apply once the display is back.</span>`}
      </div>
      <div class="strip-row">
        <ha-sortable
          draggable-selector=".thumb"
          .disabled=${this.narrow}
          @item-moved=${(d) => {
      d.stopPropagation(), this._setRotation(Ci(i, d.detail.oldIndex, d.detail.newIndex), "reorder the rotation");
    }}
        >
          <div class="strip" role="list">
            ${i.map((d, h) => {
      var E, S;
      const p = e.get(d), g = d === n, v = this._skipped.includes(d), f = Object.keys(((E = this.device.view_overrides) == null ? void 0 : E[d]) ?? {}).length, x = v ? `${p.name} (skipped when cycling)` : p.name;
      return c`<div class="thumb ${g ? "current" : ""} ${v ? "skipped" : ""}" role="listitem" data-view-id=${d}>
                <button
                  class="reset thumb-button focus-ring"
                  aria-current=${g ? "true" : "false"}
                  aria-label=${t ? `Show ${x} now` : x}
                  title=${g ? `${x} (on screen)` : t ? `Show ${x} now` : x}
                  aria-disabled=${t ? "false" : "true"}
                  @click=${() => t && this._show(d)}
                >
                  ${this.thumbs.get(d) ? c`<img src=${this.thumbs.get(d)} alt="" draggable="false" />` : c`<span class="skeleton"></span>`}
                  <span class="thumb-name ellipsis">${p.name}</span>
                </button>
                ${v ? c`<span class="skip-badge" title="Skipped when cycling"><ha-icon icon="mdi:debug-step-over"></ha-icon></span>` : u}
                ${f ? c`<span class="override-badge" title="Customized for ${this.device.name} (${V(f, "slot")})"><ha-icon icon="mdi:tune-variant"></ha-icon></span>` : u}
                <gm-menu
                  class="thumb-menu"
                  label="${p.name} actions"
                  .items=${[
        { key: "show", label: "Show now", icon: "mdi:monitor-eye", disabled: g || !t },
        { key: "edit", label: "Edit view", icon: "mdi:pencil" },
        {
          key: "customize",
          label: "Customize for this display",
          icon: "mdi:tune-variant",
          disabled: !((S = p.widgets) != null && S.length)
        },
        { key: "earlier", label: "Move earlier", icon: "mdi:arrow-left", disabled: h === 0 },
        { key: "later", label: "Move later", icon: "mdi:arrow-right", disabled: h === i.length - 1 },
        v ? { key: "cycle", label: "Include when cycling", icon: "mdi:sync" } : { key: "skip", label: "Skip when cycling", icon: "mdi:debug-step-over" },
        { key: "remove", label: "Remove from this display", icon: "mdi:playlist-remove", danger: !0 }
      ]}
                  @action=${(b) => this._thumbAction(d, this._rotation.indexOf(d), b.detail)}
                ></gm-menu>
              </div>`;
    })}
          </div>
        </ha-sortable>
        ${r.length || !i.length ? c`<button
              class="reset add-thumb focus-ring ${i.length ? "" : "wide"}"
              @click=${() => {
      this._adding = /* @__PURE__ */ new Set(), this._addOpen = !0;
    }}
              ?disabled=${!r.length}
            >
              <ha-svg-icon .path=${z.plus}></ha-svg-icon>
              <span>${i.length ? "Add" : "Add views to show on this display"}</span>
              ${i.length ? u : c`<span class="muted">Until then it shows the welcome screen.</span>`}
            </button>` : u}
      </div>
    </div>`;
  }
  _renderAddDialog() {
    const t = this.views.filter((i) => !this._rotation.includes(i.id)), e = (i) => {
      const s = new Set(this._adding);
      s.has(i) ? s.delete(i) : s.add(i), this._adding = s;
    };
    return c`<gm-dialog open heading="Add to ${this.device.name}" @cancel=${() => this._addOpen = !1}>
      <div class="pick-grid">
        ${t.map(
      (i) => c`<label class="pick ${this._adding.has(i.id) ? "on" : ""}">
            <input type="checkbox" .checked=${this._adding.has(i.id)} @change=${() => e(i.id)} />
            ${this.thumbs.get(i.id) ? c`<img src=${this.thumbs.get(i.id)} alt="" />` : c`<span class="skeleton"></span>`}
            <span class="ellipsis">${i.name}</span>
          </label>`
    )}
      </div>
      <ha-button slot="actions" appearance="plain" @click=${() => this._addOpen = !1}>Cancel</ha-button>
      <ha-button
        slot="actions"
        variant="brand"
        appearance="accent"
        ?disabled=${!this._adding.size}
        @click=${() => {
      this._addOpen = !1;
      const i = t.filter((s) => this._adding.has(s.id)).map((s) => s.id);
      this._setRotation(Ei(this._rotation, i), "add the views");
    }}
        >Add ${this._adding.size ? V(this._adding.size, "view") : ""}</ha-button
      >
    </gm-dialog>`;
  }
};
P.styles = [
  $e,
  B`
      :host {
        display: block;
        min-width: 0;
      }
      ha-card {
        overflow: hidden;
      }
      .top {
        display: flex;
        gap: 24px;
        padding: 20px;
        align-items: flex-start;
      }
      .top.narrow {
        flex-direction: column;
        align-items: center;
        padding: 16px;
        gap: 16px;
      }
      .info {
        flex: 1;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 10px;
        width: 100%;
      }
      .name-row {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      h2 {
        font-size: 22px;
        font-weight: 400;
        line-height: 28px;
        min-width: 0;
      }
      .status {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        color: var(--secondary-text-color);
        white-space: nowrap;
      }
      .device-link {
        margin-left: auto;
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 5px 10px;
        border-radius: 999px;
        border: 1px solid var(--divider-color);
        color: var(--secondary-text-color);
        text-decoration: none;
        font-size: 12px;
        font-weight: 500;
        white-space: nowrap;
        --mdc-icon-size: 16px;
        transition: border-color 0.12s, color 0.12s, background 0.12s;
      }
      .device-link:hover {
        border-color: var(--primary-color);
        color: var(--primary-color);
        background: color-mix(in srgb, var(--primary-color) 10%, transparent);
      }
      .led {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--disabled-text-color);
      }
      .online .led {
        background: var(--success-color, #43a047);
        box-shadow: 0 0 0 3px rgba(67, 160, 71, 0.18);
      }
      .retrying .led,
      .starting .led {
        background: var(--warning-color, #ffa600);
      }
      .failed .led {
        background: var(--error-color, #db4437);
      }
      .not-loaded .reason {
        margin-bottom: 4px;
        font-size: 12px;
        line-height: 16px;
        overflow-wrap: anywhere;
        color: var(--secondary-text-color);
      }
      .host {
        margin-top: -8px;
        font-size: 13px;
        color: var(--secondary-text-color);
        text-decoration: none;
        width: fit-content;
      }
      .host:hover {
        text-decoration: underline;
      }
      .now {
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 48px;
        padding: 4px 4px 4px 14px;
        border-radius: 12px;
        background: var(--secondary-background-color);
        font-size: 14px;
      }
      .now-label {
        color: var(--secondary-text-color);
        white-space: nowrap;
      }
      .now-view {
        flex: 1;
        min-width: 0;
        font-weight: 500;
      }
      .now > ha-button {
        margin-left: auto;
      }
      .stepper {
        display: flex;
        margin-left: auto;
      }
      .controls {
        display: flex;
        flex-direction: column;
      }
      .control {
        display: flex;
        align-items: center;
        gap: 12px;
        min-height: 52px;
        padding-left: 14px;
        color: var(--secondary-text-color);
      }
      .control + .control {
        border-top: 1px solid var(--divider-color);
      }
      .control ha-icon {
        flex: none;
      }
      .value {
        width: 44px;
        text-align: right;
        font-variant-numeric: tabular-nums;
        color: var(--primary-text-color);
        font-size: 14px;
      }
      .switch-label {
        color: var(--primary-text-color);
        font-size: 14px;
        cursor: pointer;
      }
      .interval {
        width: 120px;
      }
      .screen-empty {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 8px;
      }
      .screen-badge {
        position: absolute;
        right: 8px;
        bottom: 8px;
        width: 32px;
        height: 32px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        background: rgba(0, 0, 0, 0.7);
        color: #fff;
      }
      .rotation {
        border-top: 1px solid var(--divider-color);
        padding: 14px 20px 18px;
        display: flex;
        flex-direction: column;
        gap: 12px;
      }
      .rotation-head {
        display: flex;
        align-items: baseline;
        column-gap: 12px;
        row-gap: 2px;
        flex-wrap: wrap;
        font-size: 13px;
      }
      .caption {
        font-size: 12px;
        font-weight: 500;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--secondary-text-color);
      }
      .strip-row {
        display: flex;
        gap: 12px;
        overflow-x: auto;
        padding: 4px 2px 6px;
        scrollbar-width: thin;
      }
      ha-sortable {
        display: contents;
      }
      .strip {
        display: flex;
        gap: 12px;
      }
      .thumb {
        position: relative;
        flex: none;
        width: 92px;
      }
      .thumb-button {
        display: flex;
        flex-direction: column;
        gap: 6px;
        width: 100%;
        border-radius: 10px;
      }
      .thumb img,
      .thumb .skeleton {
        display: block;
        width: 92px;
        height: 92px;
        border-radius: 10px;
        background-color: #000;
        box-shadow: 0 0 0 1px var(--divider-color);
        transition: box-shadow 0.15s, transform 0.15s;
      }
      .thumb-button:hover:not([aria-disabled="true"]) img {
        transform: translateY(-2px);
      }
      /* Not "disabled": a disabled button swallows the pointer events the
         sortable needs, and the rotation stays reorderable. */
      .thumb-button[aria-disabled="true"] {
        cursor: default;
      }
      .thumb.current img {
        box-shadow:
          0 0 0 2px var(--card-background-color),
          0 0 0 4px var(--primary-color);
      }
      .thumb.skipped img,
      .thumb.skipped .skeleton {
        opacity: 0.4;
      }
      .skip-badge {
        position: absolute;
        top: 4px;
        left: 4px;
        display: flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        border-radius: 50%;
        background: rgba(0, 0, 0, 0.6);
        color: #fff;
        --mdc-icon-size: 16px;
        pointer-events: none;
      }
      .override-badge {
        position: absolute;
        top: 64px;
        left: 4px;
        display: flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        border-radius: 50%;
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        --mdc-icon-size: 15px;
        pointer-events: none;
      }
      .thumb-name {
        display: block;
        font-size: 12px;
        line-height: 16px;
        color: var(--secondary-text-color);
        text-align: center;
      }
      .thumb.current .thumb-name {
        color: var(--primary-color);
        font-weight: 500;
      }
      .thumb-menu {
        position: absolute;
        top: 4px;
        right: 4px;
        border-radius: 50%;
        background: rgba(0, 0, 0, 0.6);
        --mdc-icon-button-size: 32px;
        --mdc-icon-size: 18px;
        color: #fff;
        opacity: 0;
        transition: opacity 0.12s;
      }
      .thumb:hover .thumb-menu,
      .thumb:focus-within .thumb-menu,
      .narrow ~ .rotation .thumb-menu {
        opacity: 1;
      }
      @media (hover: none) {
        .thumb-menu {
          opacity: 1;
        }
      }
      .add-thumb {
        flex: none;
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        gap: 4px;
        width: 92px;
        height: 92px;
        border-radius: 10px;
        border: 2px dashed var(--divider-color);
        color: var(--secondary-text-color);
        font-size: 13px;
        --mdc-icon-size: 24px;
      }
      .add-thumb:hover {
        border-color: var(--primary-color);
        color: var(--primary-color);
      }
      .add-thumb.wide {
        width: 100%;
        height: auto;
        padding: 20px;
        text-align: center;
      }
      .add-thumb[disabled] {
        opacity: 0.5;
        cursor: default;
      }
      .pick-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
        gap: 12px;
        max-height: 50vh;
        overflow: auto;
        padding: 4px;
      }
      .pick {
        position: relative;
        display: flex;
        flex-direction: column;
        gap: 6px;
        font-size: 12px;
        color: var(--primary-text-color);
        cursor: pointer;
      }
      .pick img,
      .pick .skeleton {
        width: 100%;
        aspect-ratio: 1;
        border-radius: 10px;
        background-color: #000;
        box-shadow: 0 0 0 1px var(--divider-color);
      }
      .pick.on img,
      .pick.on .skeleton {
        box-shadow: 0 0 0 3px var(--primary-color);
      }
      .pick input {
        position: absolute;
        top: 6px;
        left: 6px;
        width: 18px;
        height: 18px;
        accent-color: var(--primary-color);
      }
    `
];
H([
  _({ attribute: !1 })
], P.prototype, "hass", 2);
H([
  _({ attribute: !1 })
], P.prototype, "api", 2);
H([
  _({ attribute: !1 })
], P.prototype, "device", 2);
H([
  _({ attribute: !1 })
], P.prototype, "views", 2);
H([
  _({ attribute: !1 })
], P.prototype, "thumbs", 2);
H([
  _({ type: Boolean })
], P.prototype, "narrow", 2);
H([
  m()
], P.prototype, "_rotation", 2);
H([
  m()
], P.prototype, "_skipped", 2);
H([
  m()
], P.prototype, "_addOpen", 2);
H([
  m()
], P.prototype, "_adding", 2);
H([
  m()
], P.prototype, "_brightness", 2);
P = H([
  J("gm-device-card")
], P);
function qi(t, e, i) {
  return t.filter((s) => s.assigned_views.includes(e)).filter((s) => {
    var n, o;
    const r = (n = s.entities) == null ? void 0 : n.animations;
    return r !== void 0 && ((o = i[r]) == null ? void 0 : o.state) === "off";
  }).map((s) => s.name);
}
function Bi(t, e) {
  return t ? "Rendering the animation…" : e ? "Playing the animation." : "";
}
const Wi = (t) => JSON.stringify([t.layout, t.theme, t.widgets, t.custom_slots ?? null]), Fi = (t) => t.animated || t.too_large;
class Gi {
  constructor(e = 4, i = 12e4, s = Date.now) {
    this.max = e, this.ttlMs = i, this.now = s, this.entries = /* @__PURE__ */ new Map();
  }
  get(e) {
    const i = this.entries.get(e);
    if (i) {
      if (this.now() - i.at > this.ttlMs) {
        this.entries.delete(e);
        return;
      }
      return i.value;
    }
  }
  set(e, i) {
    for (this.entries.delete(e), this.entries.set(e, { value: i, at: this.now() }); this.entries.size > this.max; ) {
      const s = this.entries.keys().next().value;
      this.entries.delete(s);
    }
  }
  /** Drop an entry: live data moved on, or the frame failed to render. */
  delete(e) {
    this.entries.delete(e);
  }
  clear() {
    this.entries.clear();
  }
}
class Ji {
  constructor(e) {
    this.opts = e, this.draft = null, this.animatable = null, this.inFlight = !1, this.wanted = !1, this.disposed = !1, this.state = { result: null, loading: !1, error: null };
  }
  /** The draft changed: show its still, play it once it settles. */
  edit(e) {
    if (this.draft !== null && this.opts.key(e) === this.opts.key(this.draft)) return;
    this.draft = e, this.animatable = null, clearTimeout(this.timer), this.timer = void 0;
    const i = this.opts.cache.get(this.opts.key(e));
    if (i !== void 0) {
      this.set({ result: i, error: null });
      return;
    }
    this.set({ result: null, error: null }), this.timer = setTimeout(() => {
      this.timer = void 0, this.run();
    }, this.opts.delay ?? 1e3);
  }
  /** The current draft's still arrived: does it have anything to play? */
  still(e) {
    this.animatable = e, this.timer === void 0 && this.run();
  }
  /**
   * Render the current draft again now, from fresh rather than the cache.
   *
   * For a playing GIF whose live content went stale, or a frame that
   * failed to render: the cache would hand the same frame back, so its
   * entry goes too. The frame already on screen stays until the new one
   * arrives, as a display keeps its last image while it re-renders.
   */
  refresh() {
    const e = this.draft;
    e !== null && (this.opts.cache.delete(this.opts.key(e)), this.run(!0));
  }
  dispose() {
    clearTimeout(this.timer), this.disposed = !0;
  }
  run(e = !1) {
    const i = this.draft;
    if (i === null || !this.animatable || this.state.result !== null && !e) return;
    const s = this.opts.key(i), r = this.opts.cache.get(s);
    if (r !== void 0) {
      this.set({ result: r, loading: !1, error: null });
      return;
    }
    if (this.inFlight) {
      this.wanted = !0;
      return;
    }
    this.inFlight = !0, this.set({ loading: !0, error: null }), this.opts.fetch(i).then(
      (n) => {
        this.opts.keep(n) && this.opts.cache.set(s, n), this.settle(s, { result: n });
      },
      (n) => this.settle(s, { error: L(n) })
    );
  }
  settle(e, i) {
    if (this.inFlight = !1, this.disposed) return;
    const s = this.draft !== null && this.opts.key(this.draft) === e;
    this.set({ loading: !1, ...s ? i : {} }), this.wanted && (this.wanted = !1, this.run());
  }
  set(e) {
    this.state = { ...this.state, ...e }, this.opts.onChange(this.state);
  }
}
const Ki = /* @__PURE__ */ new Set(["empty", "html_empty", "unknown_option"]), le = (t) => `“${String(t)}”`;
function yt(t) {
  return t.charAt(0).toUpperCase() + t.slice(1);
}
function Ie(t) {
  return (t.texts ?? []).map((i, s) => {
    var n;
    const r = (n = t.px) == null ? void 0 : n[s];
    return r ? `${le(i)} (${r}px over)` : le(i);
  }).join(", ");
}
function Ue(t, e) {
  var s;
  const i = t.option ?? "";
  return ((s = e == null ? void 0 : e.options.find((r) => r.key === i)) == null ? void 0 : s.label) ?? i;
}
function Zi(t, e) {
  return t == null ? `above the maximum (${e})` : e == null ? `below the minimum (${t})` : `outside ${t} to ${e}`;
}
function Yi(t, e = {}) {
  if (Ki.has(t.kind)) return null;
  const { schema: i } = e, s = (n = "") => {
    var o;
    return ((o = e.entityName) == null ? void 0 : o.call(e, n)) ?? n;
  }, r = (n) => ({ severity: "warning", text: n });
  switch (t.kind) {
    case "text_overflow":
      return r(`Text runs off the side of the cell: ${Ie(t)}`);
    case "text_cut":
      return r(`Text is cut off at the top or bottom of the cell: ${Ie(t)}`);
    case "text_ellipsis":
      return r(
        `Text doesn't fit even at the smallest size, so the display cuts it short: ${Ie(t)}`
      );
    case "template_names":
      return r(
        `The template uses names that don't exist here: ${(t.names ?? []).join(", ")}. Home Assistant's own template extensions aren't available in HTML widgets.`
      );
    case "keyframes_still":
      return r("The template has @keyframes, but Animate is off: the display shows a still.");
    case "entity_missing":
      return r(`${t.entity_id} doesn't exist.`);
    case "entity_unavailable":
      return { severity: "info", text: `${s(t.entity_id)} is ${t.state}.` };
    case "not_numeric":
      return r(
        `${(i == null ? void 0 : i.name) ?? yt(t.widget ?? "This widget")} needs a number, but ${s(t.entity_id)} is ${le(t.state)}.`
      );
    case "option_value":
      return r(`${Ue(t, i)}: ${le(t.value)} isn't one of its choices.`);
    case "option_not_number":
      return r(`${Ue(t, i)}: ${le(t.value)} isn't a number.`);
    case "option_out_of_range":
      return r(
        `${Ue(t, i)}: ${t.value} is ${Zi(t.min, t.max)}.`
      );
    case "unknown_type":
      return t.type ? r(`There is no ${le(t.type)} widget: the display leaves this cell empty.`) : null;
    case "invalid_options":
      return r("This widget's settings can't be read: the cell shows an error.");
    default:
      return r(`${yt(t.message)}${/[.!?]$/.test(t.message) ? "" : "."}`);
  }
}
function Xi(t, e = () => ({})) {
  const i = /* @__PURE__ */ new Map();
  for (const s of t ?? []) {
    const r = Yi(s, e(s.slot));
    if (!r) continue;
    const n = i.get(s.slot) ?? [];
    n.some((o) => o.text === r.text) || n.push(r), i.set(s.slot, n);
  }
  for (const s of i.values())
    s.sort((r, n) => +(r.severity === "info") - +(n.severity === "info"));
  return i;
}
function Qi(t) {
  return t != null && t.length ? t.some((e) => e.severity === "warning") ? "warning" : "info" : null;
}
const we = 70, ke = 64, ve = 12, T = 0.015, $ = (t) => Math.round(t * 1e4) / 1e4, es = 0.05;
function bt(t) {
  const e = [...new Set(t)].sort((r, n) => r - n), i = /* @__PURE__ */ new Map();
  let s = 0;
  for (; s < e.length; ) {
    let r = s;
    for (; r + 1 < e.length && e[r + 1] - e[s] <= es; ) r++;
    const n = e.slice(s, r + 1), o = n[0], a = n[n.length - 1];
    let l = (o + a) / 2;
    o <= 0.02 ? l = 0 : a >= 0.98 && (l = 1), l = $(l);
    for (const d of n) i.set(d, l);
    s = r + 1;
  }
  return i;
}
function ts(t) {
  if (!t.length) return [[0, 0, 1, 1]];
  const e = Math.min(...t.map(([h]) => h)), i = Math.min(...t.map(([, h]) => h)), s = Math.max(...t.map(([h, , p]) => h + p)), r = Math.max(...t.map(([, h, , p]) => h + p)), n = s - e || 1, o = r - i || 1, a = t.map(([h, p, g, v]) => {
    const f = $((h - e) / n), x = $((p - i) / o), E = $((h + g - e) / n), S = $((p + v - i) / o);
    return [f, x, E, S];
  }), l = bt(a.flatMap(([h, , p]) => [h, p])), d = bt(a.flatMap(([, h, , p]) => [h, p]));
  return a.map(([h, p, g, v]) => {
    const f = l.get(h) ?? h, x = d.get(p) ?? p, E = l.get(g) ?? g, S = d.get(v) ?? v;
    return [f, x, $(Math.max(0.01, E - f)), $(Math.max(0.01, S - x))];
  });
}
function Je(t, e, i, s = 2) {
  const r = t[e];
  return !r || t.length + (s - 1) > ve ? !1 : r[2] * i / s >= we;
}
function Ke(t, e, i, s = 2) {
  const r = t[e];
  return !r || t.length + (s - 1) > ve ? !1 : r[3] * i / s >= ke;
}
function is(t, e, i, s, r = 2) {
  const n = e[i];
  if (!n) return t;
  const [o, a, l, d] = n, h = [];
  for (let f = 0; f < r; f++)
    if (s === "h") {
      const x = $(o + l * f / r), E = f === r - 1 ? $(o + l) : $(o + l * (f + 1) / r);
      h.push([x, a, $(E - x), d]);
    } else {
      const x = $(a + d * f / r), E = f === r - 1 ? $(a + d) : $(a + d * (f + 1) / r);
      h.push([o, x, l, $(E - x)]);
    }
  const p = r - 1, g = [...e.slice(0, i), ...h, ...e.slice(i + 1)], v = t.widgets.map(
    (f) => f.slot > i ? { ...f, slot: f.slot + p } : f
  );
  return {
    ...t,
    layout: "custom",
    custom_slots: g,
    widgets: v
  };
}
const ss = (t, e) => e === "v" ? t[0] : t[1], tt = (t, e) => e === "v" ? t[0] + t[2] : t[1] + t[3], Ht = (t, e) => e === "v" ? [t[1], t[1] + t[3]] : [t[0], t[0] + t[2]];
function rs(t, e) {
  const i = t.map((r) => tt(r, e)).filter((r) => r < 1 - T).sort((r, n) => r - n), s = [];
  for (const r of i) {
    const n = s[s.length - 1];
    n && r - n[n.length - 1] <= T ? n.push(r) : s.push([r]);
  }
  return s.map(
    (r) => $(r.reduce((n, o) => n + o, 0) / r.length)
  );
}
function ns(t, e, i) {
  const s = t.map((n, o) => {
    const [a, l] = Ht(n, e);
    return { idx: o, from: a, to: l };
  }).filter(({ idx: n }) => {
    const o = t[n];
    return Math.abs(tt(o, e) - i) < T || Math.abs(ss(o, e) - i) < T;
  }).sort((n, o) => n.from - o.from || n.idx - o.idx), r = [];
  for (const n of s) {
    const o = r[r.length - 1], a = o ? Math.max(...o.map((l) => l.to)) : -1 / 0;
    o && n.from <= a + T ? o.push(n) : r.push([n]);
  }
  return r.map((n) => n.map((o) => o.idx).sort((o, a) => o - a));
}
function $t(t, e = "aligned") {
  if (e === "cell") {
    const s = [];
    for (let r = 0; r < t.length; r++) {
      const [n, o, a, l] = t[r];
      for (let d = 0; d < t.length; d++) {
        if (r === d) continue;
        const [h, p, g, v] = t[d], f = Math.abs(o - p) < T && Math.abs(l - v) < T, x = Math.abs(n - h) < T && Math.abs(a - g) < T;
        f && Math.abs(n + a - h) < T ? s.push({ axis: "v", pos: $(n + a), before: [r], after: [d], span: [o, $(o + l)] }) : x && Math.abs(o + l - p) < T && s.push({ axis: "h", pos: $(o + l), before: [r], after: [d], span: [n, $(n + a)] });
      }
    }
    return s;
  }
  const i = (s) => {
    const r = [];
    for (const n of rs(t, s))
      for (const o of ns(t, s, n)) {
        const a = [], l = [];
        for (const h of o)
          Math.abs(tt(t[h], s) - n) < T ? a.push(h) : l.push(h);
        if (!a.length || !l.length) continue;
        const d = o.map((h) => Ht(t[h], s));
        r.push({
          axis: s,
          pos: n,
          before: a,
          after: l,
          span: [
            $(Math.min(...d.map(([h]) => h))),
            $(Math.max(...d.map(([, h]) => h)))
          ]
        });
      }
    return r;
  };
  return [...i("v"), ...i("h")];
}
function os(t, e, i, s, r, n) {
  const o = i.axis === "v" ? we / r : ke / n;
  let a = 0, l = 1;
  for (const g of i.before) {
    const v = i.axis === "v" ? e[g][0] : e[g][1];
    a = Math.max(a, v + o);
  }
  for (const g of i.after) {
    const v = i.axis === "v" ? e[g][0] + e[g][2] : e[g][1] + e[g][3];
    l = Math.min(l, v - o);
  }
  if (a > l) return { view: t, pos: i.pos };
  const d = Math.round(s * 20) / 20, h = $(Math.max(a, Math.min(l, d))), p = e.map((g) => [...g]);
  for (const g of i.before)
    i.axis === "v" ? p[g][2] = $(h - p[g][0]) : p[g][3] = $(h - p[g][1]);
  for (const g of i.after)
    if (i.axis === "v") {
      const v = p[g][0] + p[g][2];
      p[g][0] = h, p[g][2] = $(v - h);
    } else {
      const v = p[g][1] + p[g][3];
      p[g][1] = h, p[g][3] = $(v - h);
    }
  return {
    view: {
      ...t,
      layout: "custom",
      custom_slots: p
    },
    pos: h
  };
}
function as(t, e, i, s) {
  const r = e[i], n = e[s];
  if (!r || !n || i === s) return { view: t, selectedSlot: i };
  const o = Math.min(i, s), a = Math.max(i, s), l = $(Math.min(r[0], n[0])), d = $(Math.min(r[1], n[1])), h = $(Math.max(r[0] + r[2], n[0] + n[2])), p = $(Math.max(r[1] + r[3], n[1] + n[3])), g = [l, d, $(h - l), $(p - d)], v = e.map((b, W) => W === o ? g : b).filter((b, W) => W !== a), f = t.widgets.find((b) => b.slot === i && b.type), x = t.widgets.find((b) => b.slot === s && b.type), E = f ?? x, S = t.widgets.filter((b) => b.slot !== i && b.slot !== s).map((b) => b.slot > a ? { ...b, slot: b.slot - 1 } : b);
  return E && S.push({ ...E, slot: o }), {
    view: {
      ...t,
      layout: "custom",
      custom_slots: v,
      widgets: S
    },
    selectedSlot: o
  };
}
function ls(t, e, i) {
  return e.filter((s) => s.assigned_views.includes(i)).filter((s) => {
    const r = s.width ?? 240, n = s.height ?? 240;
    return t.some(([, , o, a]) => o * r < we || a * n < ke);
  }).map((s) => s.name);
}
function Rt(t, e, i) {
  const s = e || 240, r = i || 240, n = 2 / s, o = 2 / r, a = 1 - 2 * n, l = 1 - 2 * o, d = 4 / s, h = 4 / r, p = 2e-3;
  return t.map(([g, v, f, x]) => {
    const E = n + g * a + (g > p ? d : 0), S = o + v * l + (v > p ? h : 0), b = n + (g + f) * a - (g + f < 1 - p ? d : 0), W = o + (v + x) * l - (v + x < 1 - p ? h : 0);
    return [E, S, Math.max(0.01, b - E), Math.max(0.01, W - S)];
  });
}
const cs = {
  "1x1": [
    224,
    216
  ],
  "1x2": [
    108,
    224
  ],
  "2x1": [
    224,
    108
  ],
  "2x2": [
    108,
    108
  ],
  "2x3": [
    69,
    108
  ],
  "3x2": [
    108,
    69
  ],
  "3x3": [
    72,
    72
  ]
}, ds = {
  attribute_list: "attribute_list",
  camera: "camera",
  candlestick: "candlestick",
  chart: "chart",
  climate: "climate",
  clock: "clock",
  datetime: "datetime",
  entity: "entity_icon",
  gauge: "gauge_bar",
  image: "image",
  media: "media",
  multi_entity: "multi_entity",
  multi_progress: "multi_progress",
  progress: "progress",
  status: "status",
  status_list: "status_list",
  text: "text",
  weather: "weather"
}, jt = {
  sizes: cs,
  samples: ds
}, It = jt.sizes, hs = jt.samples;
function xt(t, e) {
  return [t < 100, e < 100, Math.min(t, e) < 130];
}
function Ut(t, e) {
  const i = xt(t, e);
  let s = "", r = 1 / 0;
  for (const [n, [o, a]] of Object.entries(It)) {
    const d = xt(o, a).filter((h, p) => h !== i[p]).length * 10 + Math.abs(Math.log(t / o)) + Math.abs(Math.log(e / a));
    d < r && (s = n, r = d);
  }
  return s;
}
function ps(t, e, i, s, r) {
  const n = hs[i];
  return !n || !(s > 0) || !(r > 0) ? null : `${t}/${n}_${Ut(s, r)}.png?v=${encodeURIComponent(e)}`;
}
function us(t) {
  return It[t];
}
var gs = Object.defineProperty, vs = Object.getOwnPropertyDescriptor, A = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? vs(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && gs(e, i, r), r;
};
let D = class extends N {
  constructor() {
    super(...arguments), this.logicalRects = [], this.rects = [], this.slotNames = [], this.problems = /* @__PURE__ */ new Map(), this.overrides = {}, this.selected = 0, this.count = 1, this.selectedDeviceId = null, this.selectedDeviceName = "", this.previewWidth = 240, this.previewHeight = 240, this._dragFrom = null, this._activeDragDiv = null, this._live = null, this._hoveredDiv = null, this._hoveredSlot = null, this._hoveredSeam = null, this._splitPreview = null, this._mergePreview = null, this._disabledSplitHint = null;
  }
  willUpdate(t) {
    t.has("draft") && (this._splitPreview = null, this._mergePreview = null, this._hoveredDiv = null, this._hoveredSeam = null, this._disabledSplitHint = null, this._hoveredSlot !== null && this._hoveredSlot >= this.count && (this._hoveredSlot = null));
  }
  disconnectedCallback() {
    var t;
    (t = this._stopDrag) == null || t.call(this), super.disconnectedCallback();
  }
  updated() {
    const t = this.closest("gm-screen");
    t && (t.dim = this._previewing);
  }
  get _previewing() {
    return !!(this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview);
  }
  /** The cells the hit targets sit on: the live ones mid divider-drag. */
  get _visual() {
    var e;
    const t = this._live;
    return t && t.layout === "custom" && ((e = t.custom_slots) != null && e.length) ? Rt(
      t.custom_slots.slice(0, this.count),
      this.previewWidth,
      this.previewHeight
    ) : this.rects;
  }
  _emit(t, e) {
    this.dispatchEvent(new CustomEvent(t, { detail: e, bubbles: !0, composed: !0 }));
  }
  _clearHover() {
    this._hoveredSlot = null, this._hoveredSeam = null, this._hoveredDiv = null, this._splitPreview = null, this._mergePreview = null, this._disabledSplitHint = null;
  }
  _overlayKeys(t) {
    const e = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[t.key];
    if (e === void 0) return;
    t.preventDefault();
    const i = (this.selected + e + this.count) % this.count;
    this._emit("select-slot", { slot: i }), this.updateComplete.then(
      () => {
        var s;
        return (s = this.renderRoot.querySelectorAll(".slot-hit")[i]) == null ? void 0 : s.focus();
      }
    );
  }
  _startDividerDrag(t, e) {
    t.stopPropagation(), t.preventDefault();
    const i = this.renderRoot.querySelector(".overlay");
    if (!i) return;
    const s = this.draft;
    let r = s, n = this.logicalRects, o = { ...e }, a = !1;
    this._activeDragDiv = o;
    const l = i.getBoundingClientRect(), d = (p) => {
      const g = e.axis === "v" ? (p.clientX - l.left) / l.width : (p.clientY - l.top) / l.height, { view: v, pos: f } = os(
        r,
        n,
        o,
        g,
        this.previewWidth,
        this.previewHeight
      );
      f !== o.pos && v.custom_slots && (a = !0, r = v, n = v.custom_slots, o = { ...o, pos: f }, this._live = r, this._activeDragDiv = o, this._emit("resize-preview", { view: v }));
    }, h = () => {
      this._stopDrag = void 0, this._activeDragDiv = null, this._live = null, window.removeEventListener("pointermove", d), window.removeEventListener("pointerup", h), window.removeEventListener("pointercancel", h), a && this._emit("resize-commit", { view: r, before: s });
    };
    window.addEventListener("pointermove", d), window.addEventListener("pointerup", h), window.addEventListener("pointercancel", h), this._stopDrag = h;
  }
  render() {
    const t = this._visual, e = this._previewing;
    return c`
      <div
        class="overlay ${e ? "previewing" : ""} ${this._hoveredSlot !== null && this._hoveredSlot !== this.selected ? "hovering-other" : ""}"
        role="listbox"
        aria-label="Slots"
        @keydown=${this._overlayKeys}
        @mouseleave=${this._clearHover}
      >
        ${t.map(([i, s, r, n], o) => this._renderHit(o, i, s, r, n))}
        ${this._renderControls()}
      </div>
    `;
  }
  _renderHit(t, e, i, s, r) {
    const n = ee(this.draft, t), o = t === this.selected, a = !this.selectedDeviceId, l = this.problems.get(t) ?? [], d = Qi(l), h = this.slotNames[t];
    return c`<button
      class="slot-hit ${o ? "selected" : ""} ${n != null && n.type ? "" : "empty"} ${this._dragFrom !== null && this._dragFrom !== t ? "drop" : ""}"
      style="left:${e * 100}%;top:${i * 100}%;width:${s * 100}%;height:${r * 100}%"
      role="option"
      aria-selected=${o ? "true" : "false"}
      aria-label=${d ? `${h}, ${V(l.length, "problem")}` : h}
      title=${d ? l.map((p) => p.text).join(`
`) : u}
      tabindex=${o ? 0 : -1}
      draggable=${n != null && n.type && a ? "true" : "false"}
      @mouseenter=${() => {
      this._hoveredSlot = t, this._hoveredDiv = null, this._hoveredSeam = null, this._mergePreview = null, this._disabledSplitHint = null;
    }}
      @click=${() => this._emit("select-slot", { slot: t })}
      @dragstart=${(p) => {
      var g;
      a && (this._dragFrom = t, (g = p.dataTransfer) == null || g.setData("text/plain", String(t)));
    }}
      @dragend=${() => this._dragFrom = null}
      @dragover=${(p) => p.preventDefault()}
      @drop=${(p) => {
      p.preventDefault(), a && this._dragFrom !== null && this._dragFrom !== t && this._emit("swap-slots", { from: this._dragFrom, to: t }), this._dragFrom = null;
    }}
    >
      ${n != null && n.type ? u : c`<ha-svg-icon .path=${z.plus}></ha-svg-icon>`}
      ${this.overrides[String(t)] ? c`<span
            class="slot-override-dot"
            title="Customized for ${this.selectedDeviceName || "this display"}"
          ></span>` : u}
      ${d ? c`<span class="slot-problem ${d}" aria-hidden="true"
            ><ha-icon
              .icon=${d === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
            ></ha-icon
          ></span>` : u}
    </button>`;
  }
  /** Split pills, merge chips, dividers, ghost boxes and the hint bar. */
  _renderControls() {
    if (this.selectedDeviceId) return u;
    const t = this._visual, e = this.logicalRects, i = $t(e, "cell"), s = $t(e, "aligned").filter(
      (y) => y.before.length > 1 || y.after.length > 1
    ), r = (y) => y.axis === "v" ? `left:${y.pos * 100}%;top:${y.span[0] * 100}%;height:${(y.span[1] - y.span[0]) * 100}%` : `top:${y.pos * 100}%;left:${y.span[0] * 100}%;width:${(y.span[1] - y.span[0]) * 100}%`, n = this._hoveredSlot ?? this.selected, o = t[n], a = e[n], l = a ? Math.round(a[2] * this.previewWidth) : 0, d = a ? Math.round(a[3] * this.previewHeight) : 0, h = e.length >= ve, p = Je(e, n, this.previewWidth, 2), g = Je(e, n, this.previewWidth, 3), v = Ke(e, n, this.previewHeight, 2), f = Ke(e, n, this.previewHeight, 3), x = h ? `Maximum ${ve} cells reached` : `Too narrow to split (${l}px wide; needs ≥${we * 2}px)`, E = h ? `Maximum ${ve} cells reached` : `Too short to split (${d}px tall; needs ≥${ke * 2}px)`, S = this._splitPreview, b = S ? t[S.slot] : null, W = 4 / (this.previewWidth || 240), it = 4 / (this.previewHeight || 240), Vt = S && b ? Array.from({ length: S.parts }, (y, M) => {
      const j = M / S.parts, I = (M + 1) / S.parts;
      if (S.axis === "h") {
        const De = b[0] + b[2] * j + (M > 0 ? W : 0), Le = b[0] + b[2] * I - (M < S.parts - 1 ? W : 0);
        return `left:${De * 100}%;top:${b[1] * 100}%;width:${Math.max(0.01, Le - De) * 100}%;height:${b[3] * 100}%`;
      }
      const Z = b[1] + b[3] * j + (M > 0 ? it : 0), oe = b[1] + b[3] * I - (M < S.parts - 1 ? it : 0);
      return `left:${b[0] * 100}%;top:${Z * 100}%;width:${b[2] * 100}%;height:${Math.max(0.01, oe - Z) * 100}%`;
    }) : [], ne = this._mergePreview;
    let Pe = "";
    if (ne && t[ne[0]] && t[ne[1]]) {
      const y = t[ne[0]], M = t[ne[1]], j = Math.min(y[0], M[0]), I = Math.min(y[1], M[1]), Z = Math.max(y[0] + y[2], M[0] + M[2]), oe = Math.max(y[1] + y[3], M[1] + M[3]);
      Pe = `left:${j * 100}%;top:${I * 100}%;width:${(Z - j) * 100}%;height:${(oe - I) * 100}%`;
    }
    const Te = !ne && !S ? this._activeDragDiv ?? this._hoveredDiv : null, st = (y) => {
      const M = y.map((R) => t[R]).filter(Boolean);
      if (!M.length) return null;
      const j = Math.min(...M.map((R) => R[0])), I = Math.min(...M.map((R) => R[1])), Z = Math.max(...M.map((R) => R[0] + R[2])), oe = Math.max(...M.map((R) => R[1] + R[3])), De = Math.round((Z - j) * this.previewWidth), Le = Math.round((oe - I) * this.previewHeight);
      return {
        style: `left:${j * 100}%;top:${I * 100}%;width:${(Z - j) * 100}%;height:${(oe - I) * 100}%`,
        dim: `${De}×${Le}`
      };
    }, qt = Te ? [st(Te.before), st(Te.after)].filter(
      (y) => y !== null
    ) : [];
    let K = null;
    return this._activeDragDiv || (this._mergePreview ? K = { text: "Click to merge these two cells" } : this._splitPreview ? K = {
      text: `Click to split into ${this._splitPreview.parts} ${this._splitPreview.axis === "h" ? "columns" : "rows"}`
    } : this._disabledSplitHint ? K = { text: this._disabledSplitHint, disabled: !0 } : this._hoveredDiv && (K = {
      text: this._hoveredDiv.before.length > 1 || this._hoveredDiv.after.length > 1 ? "Drag to resize entire seam" : "Drag to resize this cell edge"
    })), c`
      ${S ? Vt.map((y) => c`<div class="ghost-merge-box" style=${y}></div>`) : u}
      ${Pe ? c`<div class="ghost-merge-box" style=${Pe}></div>` : u}
      ${qt.map(
      (y) => c`<div class="ghost-merge-box" style=${y.style}>
          ${this._activeDragDiv ? c`<span class="resize-dim">${y.dim}</span>` : u}
        </div>`
    )}
      ${this._activeDragDiv ? c`<div
            class="layout-divider dragging ${this._activeDragDiv.axis}"
            style=${r(this._activeDragDiv)}
          ></div>` : u}
      ${o && !this._activeDragDiv && !this._hoveredDiv ? c`<div
            class="cell-split-pill"
            style="left:${(o[0] + o[2]) * 100}%;top:${o[1] * 100}%"
            @pointerdown=${(y) => y.stopPropagation()}
          >
            ${this._splitPill("h", n, p, g, x)} ${this._splitPill(
      "v",
      n,
      v,
      f,
      E
    )}
          </div>` : u}
      ${i.map((y) => this._renderCellDivider(y, i, r(y)))}
      ${s.map((y) => this._renderSeamDivider(y, i, r(y)))}
      ${K ? c`<div
            class="action-hint ${K.disabled ? "disabled" : ""}"
            role="status"
            aria-live="polite"
          >
            ${K.text}
          </div>` : u}
    `;
  }
  /** The four split buttons of the pill: 2 and 3 columns, 2 and 3 rows. */
  _splitPill(t, e, i, s, r) {
    const n = t === "h", o = n ? "⬌" : "⬍";
    return c`<button
      type="button"
      class="reset pill-icon ${i ? "" : "disabled"}"
      aria-disabled=${i ? "false" : "true"}
      aria-label=${i ? `Split into 2 ${n ? "columns" : "rows"}` : r}
      @mouseenter=${() => {
      i ? (this._disabledSplitHint = null, this._splitPreview = { slot: e, axis: t, parts: 2 }) : this._disabledSplitHint = r;
    }}
      @mouseleave=${() => {
      this._splitPreview = null, this._disabledSplitHint = null;
    }}
      @click=${() => {
      i && this._emit("split-slot", { slot: e, axis: t, parts: 2 });
    }}
    >
      Split ${o}
    </button>
    ${s ? c`<button
          type="button"
          class="reset pill-icon"
          aria-label="Split into 3 ${n ? "columns" : "rows"}"
          @mouseenter=${() => {
      this._disabledSplitHint = null, this._splitPreview = { slot: e, axis: t, parts: 3 };
    }}
          @mouseleave=${() => this._splitPreview = null}
          @click=${() => this._emit("split-slot", { slot: e, axis: t, parts: 3 })}
        >
          3${o}
        </button>` : u}`;
  }
  /** A divider between two cells that don't share an edge with a third. */
  _renderCellDivider(t, e, i) {
    const s = `${t.axis}:${Math.round(t.pos * 100)}`, r = this._mergePreview !== null && this._mergePreview[0] === t.before[0] && this._mergePreview[1] === t.after[0], n = this._hoveredSeam === s;
    return c`<div
      class="layout-divider ${t.axis} ${n ? "seam-hint" : ""} ${r ? "merging-hide-line" : ""}"
      style=${i}
      role="separator"
      aria-orientation=${t.axis === "v" ? "vertical" : "horizontal"}
      aria-label="Drag to resize this cell edge"
      @mouseenter=${() => {
      this._hoveredSeam = s, this._hoveredDiv = t;
    }}
      @mouseleave=${() => {
      this._hoveredDiv = null, this._mergePreview = null, this._hoveredSeam === s && (this._hoveredSeam = null);
    }}
      @pointerdown=${(o) => this._startDividerDrag(o, t)}
    >
      <button
        type="button"
        class="reset merge-chip"
        aria-label="Merge these two cells"
        @pointerdown=${(o) => o.stopPropagation()}
        @mouseenter=${() => this._mergePreview = [t.before[0], t.after[0]]}
        @mouseleave=${() => this._mergePreview = null}
        @click=${(o) => {
      o.stopPropagation(), this._emit("merge-slots", { keep: t.before[0], drop: t.after[0] });
    }}
      >
        ${t.axis === "v" ? "⇄" : "⇅"}
      </button>
    </div>`;
  }
  /** A divider shared by a whole seam of cells. */
  _renderSeamDivider(t, e, i) {
    const s = `${t.axis}:${Math.round(t.pos * 100)}`, r = e.some(
      (a) => a.axis === t.axis && Math.abs(a.pos - t.pos) < 0.015
    ), n = this._hoveredSeam === s, o = r && n;
    return c`<div class="layout-divider full-seam ${t.axis} ${n ? "active-seam" : ""}" style=${i}>
      <div
        class="junction-hit ${t.axis} ${r ? "" : "full"} ${o ? "hint" : ""}"
        role="separator"
        aria-orientation=${t.axis === "v" ? "vertical" : "horizontal"}
        aria-label="Drag to resize entire seam"
        @mouseenter=${() => {
      this._hoveredSeam = s, this._hoveredDiv = t;
    }}
        @mouseleave=${() => {
      this._hoveredDiv = null, this._hoveredSeam === s && (this._hoveredSeam = null);
    }}
        @pointerdown=${(a) => this._startDividerDrag(a, t)}
      >
        ${r ? c`<span class="seam-chip" aria-hidden="true"
              >${t.axis === "v" ? "⇔" : "⇕"}</span
            >` : u}
      </div>
    </div>`;
  }
};
D.styles = [
  $e,
  B`
      :host {
        display: block;
      }
      .overlay {
        position: absolute;
        inset: 0;
      }
      .slot-hit {
        position: absolute;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 0;
        margin: 0;
        border: 0;
        border-radius: 6px;
        background: transparent;
        cursor: pointer;
        color: rgba(255, 255, 255, 0.85);
        --mdc-icon-size: 28px;
        transition: box-shadow 0.12s, background 0.12s;
      }
      .slot-hit:hover {
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.55);
      }
      .slot-hit.empty {
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.28);
        background-image: linear-gradient(rgba(255, 255, 255, 0.06), rgba(255, 255, 255, 0.06));
        outline: 1px dashed rgba(255, 255, 255, 0.45);
        outline-offset: -5px;
      }
      .slot-hit.selected {
        box-shadow:
          inset 0 0 0 3px var(--primary-color),
          0 0 0 1px rgba(0, 0, 0, 0.4);
        background: rgba(var(--rgb-primary-color, 3, 169, 244), 0.12);
      }
      .slot-hit.drop {
        box-shadow: inset 0 0 0 2px var(--accent-color, var(--primary-color));
      }
      .slot-hit:focus-visible {
        outline: 2px solid #fff;
        outline-offset: -6px;
      }
      /* A cell with a problem: a badge in its corner, over the picture. */
      .slot-problem {
        position: absolute;
        top: 5px;
        right: 5px;
        display: flex;
        align-items: center;
        justify-content: center;
        width: 18px;
        height: 18px;
        border-radius: 50%;
        box-shadow: 0 0 0 1.5px rgba(0, 0, 0, 0.6);
        pointer-events: none;
        --mdc-icon-size: 14px;
      }
      .slot-problem.warning {
        background: var(--warning-color, #ffa600);
        color: rgba(0, 0, 0, 0.87);
      }
      .slot-problem.info {
        background: var(--info-color, #039be5);
        color: #fff;
      }
      .slot-override-dot {
        position: absolute;
        bottom: 6px;
        left: 6px;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--primary-color);
        box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.7);
        pointer-events: none;
      }
      .layout-divider {
        position: absolute;
        z-index: 6;
        display: flex;
        align-items: center;
        justify-content: center;
        touch-action: none;
      }
      .layout-divider.v {
        width: 14px;
        margin-left: -7px;
        cursor: col-resize;
      }
      .layout-divider.h {
        height: 14px;
        margin-top: -7px;
        cursor: row-resize;
      }
      .layout-divider.full-seam {
        pointer-events: none;
        z-index: 7;
      }
      .layout-divider.full-seam.active-seam {
        z-index: 9;
      }
      .junction-hit {
        pointer-events: auto;
        position: absolute;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .seam-chip {
        width: 22px;
        height: 22px;
        border-radius: 999px;
        background: rgba(18, 22, 30, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.35);
        color: rgba(255, 255, 255, 0.85);
        font-size: 11px;
        line-height: 20px;
        text-align: center;
        opacity: 0;
        transform: scale(0.85);
        transition: opacity 0.14s ease, transform 0.14s ease, background 0.14s ease,
          border-color 0.14s ease;
        pointer-events: none;
      }
      .junction-hit.hint .seam-chip {
        opacity: 0.75;
        transform: scale(0.95);
      }
      .junction-hit:hover .seam-chip {
        opacity: 1;
        transform: scale(1);
        background: var(--primary-color);
        border-color: var(--primary-color);
        color: #fff;
      }
      .junction-hit.v {
        width: 14px;
        height: max(33.33%, 44px);
        cursor: col-resize;
      }
      .junction-hit.h {
        height: 14px;
        width: max(33.33%, 44px);
        cursor: row-resize;
      }
      .junction-hit.v.full {
        height: 100%;
      }
      .junction-hit.h.full {
        width: 100%;
      }
      .layout-divider::after {
        content: "";
        border-radius: 99px;
        background: var(--primary-color);
        opacity: 0;
        transition: opacity 0.12s ease;
      }
      .layout-divider.v::after {
        width: 2px;
        height: calc(100% - 8px);
      }
      .layout-divider.h::after {
        height: 2px;
        width: calc(100% - 8px);
      }
      .layout-divider:hover::after,
      .layout-divider.dragging::after {
        opacity: 1;
      }
      .layout-divider.merging-hide-line::after {
        opacity: 0;
      }
      .layout-divider.seam-hint .merge-chip {
        opacity: 0.7;
        transform: scale(0.92);
      }
      .layout-divider.dragging {
        pointer-events: none;
        z-index: 10;
      }
      .overlay.hovering-other:not(.previewing) .slot-hit.selected:not(.empty) {
        background: transparent;
        box-shadow: none;
      }
      .overlay.hovering-other:not(.previewing) .slot-hit.selected.empty {
        background-color: transparent;
        box-shadow: inset 0 0 0 2px rgba(255, 255, 255, 0.28);
      }
      .overlay.previewing .slot-hit.selected,
      .overlay.previewing .slot-hit.empty,
      .overlay.previewing .slot-hit:hover {
        border-color: transparent;
        background: transparent;
        background-image: none;
        box-shadow: none;
        outline: none;
      }
      .overlay.previewing .slot-hit.empty ha-svg-icon {
        opacity: 0.45;
      }
      .resize-dim {
        position: absolute;
        bottom: 4px;
        right: 6px;
        padding: 1px 5px;
        border-radius: 4px;
        background: rgba(0, 0, 0, 0.78);
        color: #fff;
        font-size: 10px;
        font-variant-numeric: tabular-nums;
        pointer-events: none;
      }
      .merge-chip {
        position: absolute;
        z-index: 8;
        width: 22px;
        height: 22px;
        border-radius: 999px;
        background: rgba(18, 22, 30, 0.92);
        border: 1px solid var(--primary-color);
        color: #fff;
        font-size: 11px;
        line-height: 20px;
        text-align: center;
        cursor: pointer;
        opacity: 0;
        transform: scale(0.85);
        transition: opacity 0.12s ease, transform 0.12s ease, background 0.12s ease;
        pointer-events: none;
      }
      .layout-divider:hover .merge-chip,
      .layout-divider:focus-within .merge-chip {
        opacity: 1;
        transform: scale(1);
        pointer-events: auto;
      }
      .merge-chip:hover {
        background: var(--primary-color);
      }
      .cell-split-pill {
        position: absolute;
        z-index: 9;
        transform: translate(calc(-100% - 6px), 6px);
        display: inline-flex;
        gap: 2px;
        padding: 2px;
        border-radius: 7px;
        background: rgba(16, 20, 28, 0.88);
        border: 1px solid rgba(255, 255, 255, 0.18);
        backdrop-filter: blur(6px);
        opacity: 0;
        transition: opacity 0.14s ease;
      }
      .overlay:hover .cell-split-pill,
      .cell-split-pill:focus-within {
        opacity: 1;
      }
      /* A touchscreen has no hover to reveal these with, and a keyboard has
         no pointer: show them when either is what's driving. */
      @media (hover: none) {
        .cell-split-pill,
        .merge-chip {
          opacity: 1;
          transform: scale(1);
          pointer-events: auto;
        }
      }
      .pill-icon {
        position: relative;
        padding: 2px 6px;
        border-radius: 5px;
        font-size: 11px;
        line-height: 16px;
        color: rgba(255, 255, 255, 0.9);
        cursor: pointer;
      }
      .pill-icon:hover:not(.disabled) {
        background: var(--primary-color);
        color: #fff;
      }
      .pill-icon.disabled {
        opacity: 0.45;
        cursor: not-allowed;
      }
      .action-hint {
        position: absolute;
        left: 50%;
        bottom: 10px;
        transform: translateX(-50%);
        z-index: 15;
        max-width: calc(100% - 20px);
        padding: 5px 12px;
        border-radius: 999px;
        background: rgba(14, 17, 23, 0.9);
        border: 1px solid rgba(255, 255, 255, 0.16);
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.5);
        backdrop-filter: blur(8px);
        color: rgba(255, 255, 255, 0.94);
        font-size: 12px;
        font-weight: 500;
        line-height: 16px;
        letter-spacing: 0.01em;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        pointer-events: none;
        animation: hint-in 0.12s ease-out;
      }
      .action-hint.disabled {
        border-color: rgba(255, 166, 0, 0.45);
        color: #ffd180;
      }
      @keyframes hint-in {
        from {
          opacity: 0;
          transform: translate(-50%, 4px);
        }
        to {
          opacity: 1;
          transform: translate(-50%, 0);
        }
      }
      .ghost-merge-box {
        position: absolute;
        box-sizing: border-box;
        z-index: 5;
        pointer-events: none;
        border-radius: 6px;
        border: 2px dashed var(--primary-color);
        background: rgba(56, 189, 248, 0.16);
      }
    `
];
A([
  _({ attribute: !1 })
], D.prototype, "draft", 2);
A([
  _({ attribute: !1 })
], D.prototype, "logicalRects", 2);
A([
  _({ attribute: !1 })
], D.prototype, "rects", 2);
A([
  _({ attribute: !1 })
], D.prototype, "slotNames", 2);
A([
  _({ attribute: !1 })
], D.prototype, "problems", 2);
A([
  _({ attribute: !1 })
], D.prototype, "overrides", 2);
A([
  _({ attribute: !1 })
], D.prototype, "selected", 2);
A([
  _({ attribute: !1 })
], D.prototype, "count", 2);
A([
  _({ attribute: !1 })
], D.prototype, "selectedDeviceId", 2);
A([
  _({ attribute: !1 })
], D.prototype, "selectedDeviceName", 2);
A([
  _({ attribute: !1 })
], D.prototype, "previewWidth", 2);
A([
  _({ attribute: !1 })
], D.prototype, "previewHeight", 2);
A([
  m()
], D.prototype, "_dragFrom", 2);
A([
  m()
], D.prototype, "_activeDragDiv", 2);
A([
  m()
], D.prototype, "_live", 2);
A([
  m()
], D.prototype, "_hoveredDiv", 2);
A([
  m()
], D.prototype, "_hoveredSlot", 2);
A([
  m()
], D.prototype, "_hoveredSeam", 2);
A([
  m()
], D.prototype, "_splitPreview", 2);
A([
  m()
], D.prototype, "_mergePreview", 2);
A([
  m()
], D.prototype, "_disabledSplitHint", 2);
D = A([
  J("gm-layout-overlay")
], D);
function ms(t) {
  if (!t || t.length !== 3) return "#000000";
  const [e, i, s] = t;
  return `#${[e, i, s].map((r) => Math.max(0, Math.min(255, r)).toString(16).padStart(2, "0")).join("")}`;
}
function wt(t) {
  const e = t.trim();
  if (!e) return null;
  const i = e.match(/^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/);
  if (i) {
    let n = i[1];
    return n.length === 3 && (n = n[0] + n[0] + n[1] + n[1] + n[2] + n[2]), [
      parseInt(n.slice(0, 2), 16),
      parseInt(n.slice(2, 4), 16),
      parseInt(n.slice(4, 6), 16)
    ];
  }
  const s = e.match(/^(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})$/);
  if (s) {
    const n = Math.min(255, parseInt(s[1], 10)), o = Math.min(255, parseInt(s[2], 10)), a = Math.min(255, parseInt(s[3], 10));
    return [n, o, a];
  }
  const r = e.match(
    /^rgb\s*\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i
  );
  if (r) {
    const n = Math.min(255, parseInt(r[1], 10)), o = Math.min(255, parseInt(r[2], 10)), a = Math.min(255, parseInt(r[3], 10));
    return [n, o, a];
  }
  return null;
}
const _s = () => ({ value: 0, color: [255, 255, 0] }), fs = () => ({ entity_id: "", target: 100 }), ys = () => ({ entity_id: "" });
function bs(t, e, i) {
  const s = t.visible_when;
  return s ? Object.entries(s).every(([r, n]) => {
    const o = e.find((l) => l.key === r);
    if (!o) return !0;
    const a = (i == null ? void 0 : i[r]) ?? o.default;
    return n.some((l) => l === a);
  }) : !0;
}
function $s(t, e) {
  return t.filter((i) => bs(i, t, e));
}
var xs = Object.defineProperty, ws = Object.getOwnPropertyDescriptor, Se = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? ws(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && xs(e, i, r), r;
};
const ks = (() => {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC", "Europe/London", "Europe/Paris", "America/New_York", "Asia/Tokyo"];
  }
})(), kt = (t) => Array.isArray(t) && t.length === 3 && t.every((e) => typeof e == "number");
let se = class extends N {
  constructor() {
    super(...arguments), this._expanded = /* @__PURE__ */ new Set(), this._friendly = (t) => {
      var e;
      return (e = this.hass.states[t]) == null ? void 0 : e.attributes.friendly_name;
    };
  }
  _emit(t, e) {
    this.dispatchEvent(new CustomEvent("option-change", { detail: { key: t, value: e } }));
  }
  render() {
    const t = $s(this.schema.options ?? [], this.widget.options), e = t.filter((s) => s.type === "boolean"), i = t.filter((s) => s.type !== "boolean");
    return c`
      ${i.map((s) => this._field(s))}
      ${e.length ? c`<div class="toggles" role="group" aria-label="Show">
            ${e.map((s) => this._toggle(s))}
          </div>` : u}
    `;
  }
  _value(t) {
    var e;
    return ((e = this.widget.options) == null ? void 0 : e[t.key]) ?? t.default;
  }
  _toggle(t) {
    const e = `opt-${t.key}`;
    return c`<label class="toggle" for=${e}>
      <span>${t.label}</span>
      <ha-switch
        id=${e}
        .checked=${!!this._value(t)}
        @change=${(i) => this._emit(t.key, i.target.checked)}
      ></ha-switch>
    </label>`;
  }
  _select(t, e, i, s) {
    const r = i.map((n) => n.value);
    return c`<ha-select
      .label=${t}
      .value=${e}
      .options=${i}
      @selected=${(n) => {
      const o = et(n.detail, r);
      o !== void 0 && o !== e && s(o);
    }}
      @closed=${(n) => n.stopPropagation()}
    >
      ${i.map((n) => c`<mwc-list-item value=${n.value}>${n.label}</mwc-list-item>`)}
    </ha-select>`;
  }
  _field(t) {
    const e = this._value(t);
    switch (t.type) {
      case "select": {
        const i = (t.options ?? []).map((s) => ({ value: s, label: s }));
        return c`<div class="field">
          ${this._select(t.label, String(e ?? ""), i, (s) => this._emit(t.key, s))}
        </div>`;
      }
      case "number":
        return c`<div class="field">
          <ha-input
            type="number"
            .label=${t.label}
            .value=${e != null ? String(e) : ""}
            .min=${t.min !== void 0 ? String(t.min) : ""}
            .max=${t.max !== void 0 ? String(t.max) : ""}
            @input=${(i) => {
          const s = i.target.value;
          this._emit(t.key, s === "" ? void 0 : parseFloat(s));
        }}
          ></ha-input>
        </div>`;
      case "text":
        return c`<div class="field">
          <ha-input
            .label=${t.label}
            .value=${e ?? ""}
            .placeholder=${t.placeholder ?? ""}
            @input=${(i) => this._emit(t.key, i.target.value)}
          ></ha-input>
        </div>`;
      case "textarea":
        return c`<div class="field">
          <label class="caption" for="ta-${t.key}">${t.label}</label>
          <textarea
            id="ta-${t.key}"
            .value=${e ?? ""}
            placeholder=${t.placeholder ?? ""}
            spellcheck="false"
            @input=${(i) => this._emit(t.key, i.target.value)}
          ></textarea>
        </div>`;
      case "icon":
        return c`<div class="field">
          <ha-icon-picker
            .hass=${this.hass}
            .label=${t.label}
            .value=${e ?? ""}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-icon-picker>
        </div>`;
      case "entity":
        return c`<div class="field">
          <ha-selector
            .hass=${this.hass}
            .selector=${{ entity: {} }}
            .value=${e ?? ""}
            .label=${t.label}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-selector>
        </div>`;
      case "color":
        return c`<div class="field">
          ${this._color(t.label, kt(e) ? e : void 0, (i) => this._emit(t.key, i), !0)}
        </div>`;
      case "timezone": {
        const i = [
          { value: "", label: "Home Assistant default" },
          ...ks.map((s) => ({ value: s, label: s }))
        ];
        return c`<div class="field">
          ${this._select(t.label, String(e ?? ""), i, (s) => this._emit(t.key, s))}
        </div>`;
      }
      case "thresholds":
        return this._thresholds(t, e ?? []);
      case "progress_items":
        return this._progressItems(t, e ?? []);
      case "status_entities":
        return this._statusEntities(t, e ?? []);
      default:
        return u;
    }
  }
  /**
   * Swatch + hex. Unset is not a colour: the device uses the theme's
   * semantic colour, so it shows hatched as "Theme default" (issue #170).
   */
  _color(t, e, i, s) {
    const r = e ? ms(e) : "", n = (o) => {
      const a = wt(o.target.value);
      a && i(a);
    };
    return c`<div class="color">
      <label class="swatch ${r ? "" : "unset"}" style=${r ? `background:${r}` : ""} title="Pick a colour">
        <input type="color" .value=${r || "#ffffff"} @input=${n} aria-label="${t} colour" />
      </label>
      <ha-input
        class="grow"
        .label=${t}
        .value=${r}
        placeholder="Theme default"
        @change=${(o) => {
      const a = o.target.value.trim();
      if (!a) return s ? i(void 0) : void 0;
      const l = wt(a);
      l && i(l);
    }}
      ></ha-input>
      ${s && r ? c`<ha-icon-button .path=${z.close} label="Use the theme's colour" @click=${() => i(void 0)}></ha-icon-button>` : u}
    </div>`;
  }
  _thresholds(t, e) {
    const i = (s) => this._emit(t.key, s);
    return c`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map(
      (s, r) => c`<div class="threshold">
          <ha-input
            class="threshold-value"
            type="number"
            label="From"
            .value=${String(s.value)}
            @input=${(n) => {
        const o = [...e];
        o[r] = { ...s, value: parseFloat(n.target.value) || 0 }, i(o);
      }}
          ></ha-input>
          ${this._color("Colour", s.color, (n) => {
        const o = [...e];
        o[r] = { ...s, color: n ?? s.color }, i(o);
      }, !1)}
          <ha-icon-button .path=${z.delete} label="Remove" @click=${() => i(e.filter((n, o) => o !== r))}></ha-icon-button>
        </div>`
    )}
      <ha-button appearance="plain" size="s" @click=${() => i([...e, _s()])}>
        <ha-svg-icon slot="start" .path=${z.plus}></ha-svg-icon>Add Threshold
      </ha-button>
    </div>`;
  }
  _rows(t, e, i, s, r) {
    const n = (a) => this._emit(t.key, a), o = (a) => {
      const l = new Set(this._expanded);
      l.has(a) ? l.delete(a) : l.add(a), this._expanded = l;
    };
    return c`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map((a, l) => {
      const d = this._expanded.has(a), h = (g) => {
        const v = { ...a, ...g };
        if (this._expanded.has(a)) {
          const x = new Set(this._expanded);
          x.delete(a), x.add(v), this._expanded = x;
        }
        const f = [...e];
        f[l] = v, n(f);
      }, p = wi(a, this._friendly, "New entity");
      return c`<div class="array-item ${d ? "open" : ""}">
          <div class="array-item-header">
            <button class="reset grow row" aria-expanded=${d ? "true" : "false"} @click=${() => o(a)}>
              ${a.entity_id ? c`<ha-state-icon .hass=${this.hass} .stateObj=${this.hass.states[a.entity_id]}></ha-state-icon>` : c`<ha-icon icon="mdi:plus-circle-outline"></ha-icon>`}
              <span class="array-item-title ellipsis grow ${a.entity_id ? "" : "muted"}">${p}</span>
            </button>
            <ha-icon-button .path=${z.up} label="Move up" .disabled=${l === 0} @click=${() => n(ye(e, l, -1))}></ha-icon-button>
            <ha-icon-button .path=${z.down} label="Move down" .disabled=${l === e.length - 1} @click=${() => n(ye(e, l, 1))}></ha-icon-button>
            <ha-icon-button
              .path=${z.delete}
              label="Remove"
              @click=${() => {
        if (this._expanded.has(a)) {
          const g = new Set(this._expanded);
          g.delete(a), this._expanded = g;
        }
        n(e.filter((g, v) => v !== l));
      }}
            ></ha-icon-button>
          </div>
          <div class="array-item-content ${d ? "" : "collapsed"}">${r(a, h)}</div>
        </div>`;
    })}
      <ha-button
        appearance="plain"
        size="s"
        @click=${() => {
      const a = s();
      n([...e, a]), this._expanded = new Set(this._expanded).add(a);
    }}
      >
        <ha-svg-icon slot="start" .path=${z.plus}></ha-svg-icon>${i}
      </ha-button>
    </div>`;
  }
  _entity(t, e) {
    return c`<ha-selector
      .hass=${this.hass}
      .selector=${{ entity: {} }}
      .value=${t}
      .label=${"Entity"}
      @value-changed=${(i) => e(i.detail.value ?? "")}
    ></ha-selector>`;
  }
  _statusEntities(t, e) {
    return this._rows(t, e, "Add Status Entity", ys, (i, s) => c`
      ${this._entity(i.entity_id, (r) => s({ entity_id: r }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(r) => s({ label: r.target.value })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(r) => s({ icon: r.detail.value || void 0 })}></ha-icon-picker>
    `);
  }
  _progressItems(t, e) {
    return this._rows(t, e, "Add Progress Item", fs, (i, s) => c`
      ${this._entity(i.entity_id, (r) => s({ entity_id: r }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(r) => s({ label: r.target.value })}></ha-input>
      <ha-input type="number" label="Target" .value=${i.target !== void 0 ? String(i.target) : "100"} @input=${(r) => s({ target: parseFloat(r.target.value) || 100 })}></ha-input>
      <ha-input label="Unit" .value=${i.unit ?? ""} placeholder="None" @input=${(r) => s({ unit: r.target.value || void 0 })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(r) => s({ icon: r.detail.value || void 0 })}></ha-icon-picker>
      ${this._color("Colour", kt(i.color) ? i.color : void 0, (r) => s({ color: r }), !0)}
    `);
  }
};
se.styles = [
  $e,
  B`
      :host {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }
      .field > * {
        display: block;
        width: 100%;
      }
      .caption {
        display: block;
        font-size: 12px;
        color: var(--secondary-text-color);
        margin-bottom: 4px;
      }
      textarea {
        width: 100%;
        min-height: 140px;
        padding: 10px 12px;
        font-family: var(--ha-font-family-code, ui-monospace, monospace);
        font-size: 13px;
        line-height: 1.5;
        color: var(--primary-text-color);
        background: var(--secondary-background-color);
        border: 1px solid var(--divider-color);
        border-radius: 8px;
        resize: vertical;
      }
      textarea:focus {
        outline: 2px solid var(--primary-color);
        outline-offset: -1px;
      }
      .toggles {
        border: 1px solid var(--divider-color);
        border-radius: 12px;
        overflow: hidden;
      }
      .toggle {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        min-height: 48px;
        padding: 0 16px;
        cursor: pointer;
        font-size: 14px;
      }
      .toggle + .toggle {
        border-top: 1px solid var(--divider-color);
      }
      .color {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .swatch {
        position: relative;
        flex: none;
        width: 40px;
        height: 40px;
        border-radius: 50%;
        border: 1px solid var(--divider-color);
        cursor: pointer;
      }
      .swatch.unset {
        background: repeating-linear-gradient(
          45deg,
          var(--secondary-background-color) 0 5px,
          var(--divider-color) 5px 10px
        );
      }
      .swatch input {
        position: absolute;
        inset: 0;
        opacity: 0;
        cursor: pointer;
        width: 100%;
        height: 100%;
      }
      .swatch:focus-within {
        outline: 2px solid var(--primary-color);
        outline-offset: 2px;
      }
      .array {
        display: flex;
        flex-direction: column;
        gap: 8px;
        align-items: stretch;
      }
      .array > ha-button {
        align-self: flex-start;
      }
      .array-title {
        font-size: 14px;
        font-weight: 500;
      }
      .threshold {
        display: grid;
        grid-template-columns: 96px 1fr auto;
        align-items: center;
        gap: 8px;
      }
      .array-item {
        border: 1px solid var(--divider-color);
        border-radius: 12px;
      }
      .array-item-header {
        display: flex;
        align-items: center;
        padding: 0 4px 0 12px;
        min-height: 48px;
        --mdc-icon-size: 20px;
      }
      .array-item-header > button {
        min-height: 48px;
        gap: 12px;
        color: var(--state-icon-color, var(--secondary-text-color));
      }
      .array-item-title {
        color: var(--primary-text-color);
        font-size: 14px;
      }
      .array-item-title.muted {
        color: var(--secondary-text-color);
      }
      .array-item-content {
        display: flex;
        flex-direction: column;
        gap: 12px;
        padding: 4px 12px 12px;
      }
      .array-item-content.collapsed {
        display: none;
      }
    `
];
Se([
  _({ attribute: !1 })
], se.prototype, "hass", 2);
Se([
  _({ attribute: !1 })
], se.prototype, "schema", 2);
Se([
  _({ attribute: !1 })
], se.prototype, "widget", 2);
Se([
  m()
], se.prototype, "_expanded", 2);
se = Se([
  J("gm-widget-options")
], se);
var Ss = Object.defineProperty, Ds = Object.getOwnPropertyDescriptor, k = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ds(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && Ss(e, i, r), r;
};
const Ve = "__shared__", As = 3, St = ["values", "home", "time", "history", "pictures", "custom"];
let w = class extends N {
  constructor() {
    super(...arguments), this.devices = [], this.initialDeviceId = null, this.previews = {
      url: "/geekmagic_previews",
      version: "dev"
    }, this._saved = "", this._slot = 0, this._tab = "widget", this._changingType = !1, this._brokenPreviews = /* @__PURE__ */ new Set(), this._saving = !1, this._discardOpen = !1, this._preview = {
      result: null,
      loading: !1,
      error: null
    }, this._animation = {
      result: null,
      loading: !1,
      error: null
    }, this._stillUrl = null, this._animationUrl = null, this._themeTiles = /* @__PURE__ */ new Map(), this._width = 1200, this._selectedDeviceId = null, this._overridesDraft = {}, this._savedOverrides = "{}", this._previewWidth = 240, this._previewHeight = 240, this._undoStack = [], this._liveView = null, this._typingField = null, this._onKeyDown = (t) => {
      if (!(t.metaKey || t.ctrlKey) || t.shiftKey || t.key.toLowerCase() !== "z") return;
      const e = t.composedPath()[0];
      e instanceof HTMLElement && (e.isContentEditable || e.tagName === "INPUT" || e.tagName === "TEXTAREA") || this._selectedDeviceId || this._undoStack.length && (t.preventDefault(), this._undo());
    }, this._queue = new gi(
      (t) => this.api.render(t, { problems: !0, ...this._renderScope() }),
      (t) => {
        const e = t.result !== this._preview.result;
        e && (this._stillUrl = t.result ? gt(t.result) : null), this._preview = t, e && t.result && this._autoplay.still(t.result.animatable);
      }
    ), this._animations = new Gi(), this._autoplay = new Ji({
      fetch: (t) => this.api.render(t, { animate: !0, ...this._renderScope() }),
      onChange: (t) => {
        var e;
        t.result !== this._animation.result && (this._animationUrl = (e = t.result) != null && e.animated ? gt(t.result) : null), this._animation = t;
      },
      key: (t) => this._scopeKey(t),
      cache: this._animations,
      keep: Fi
    }), this._resize = new ResizeObserver((t) => {
      var e;
      this._width = ((e = t[0]) == null ? void 0 : e.contentRect.width) ?? this._width;
    }), this._themeGeneration = 0, this._dirtyCache = null;
  }
  _renderScope() {
    return this._selectedDeviceId ? {
      entryId: this._selectedDeviceId,
      overrides: this._cleanedOverrides(this._selectedDeviceId)
    } : {};
  }
  _scopeKey(t) {
    const e = this._renderScope();
    return `${Wi(t)}|${e.entryId ?? ""}|${JSON.stringify(e.overrides ?? {})}`;
  }
  /** True when the shared view or any display's overrides differ from saved. */
  get dirty() {
    const t = this._draft, e = this._overridesDraft, i = this.devices, s = this._dirtyCache;
    if (s && s.draft === t && s.overrides === e && s.devices === i && s.saved === this._saved && s.savedOverrides === this._savedOverrides)
      return s.value;
    const r = JSON.stringify(t) !== this._saved || JSON.stringify(this._allCleanedOverrides()) !== this._savedOverrides;
    return this._dirtyCache = {
      draft: t,
      overrides: e,
      devices: i,
      saved: this._saved,
      savedOverrides: this._savedOverrides,
      value: r
    }, r;
  }
  get _assignedDevices() {
    return this._draft ? this.devices.filter((t) => t.assigned_views.includes(this._draft.id)) : [];
  }
  get _selectedDevice() {
    if (this._selectedDeviceId)
      return this._assignedDevices.find((t) => t.entry_id === this._selectedDeviceId);
  }
  _cleanedOverrides(t) {
    var s, r;
    const e = this._overridesDraft[t] ?? {}, i = {};
    for (const [n, o] of Object.entries(e)) {
      const a = {};
      (s = o.entity_id) != null && s.trim() && (a.entity_id = o.entity_id.trim()), (r = o.label) != null && r.trim() && (a.label = o.label.trim()), Object.keys(a).length && (i[n] = a);
    }
    return i;
  }
  _allCleanedOverrides() {
    const t = {};
    for (const e of this._assignedDevices) {
      const i = this._cleanedOverrides(e.entry_id);
      Object.keys(i).length && (t[e.entry_id] = i);
    }
    return t;
  }
  _initOverrides(t) {
    var i;
    const e = {};
    for (const s of this.devices) {
      if (!s.assigned_views.includes(t)) continue;
      const r = (i = s.view_overrides) == null ? void 0 : i[t];
      if (!r || !Object.keys(r).length) continue;
      const n = {};
      for (const [o, a] of Object.entries(r))
        n[o] = { ...a };
      e[s.entry_id] = n;
    }
    this._overridesDraft = e, this._savedOverrides = JSON.stringify(this._allCleanedOverrides());
  }
  _selectDevice(t) {
    this._selectedDeviceId !== t && (this._selectedDeviceId = t, t !== null && (this._tab = "widget", this._changingType = !1), this._autoplay.edit(this._draft), this._queue.now(this._draft));
  }
  _setSlotOverride(t, e, i) {
    const s = String(e), r = this._overridesDraft[t] ?? {}, n = { ...r[s] ?? {}, ...i };
    n.entity_id || delete n.entity_id, n.label || delete n.label;
    const o = { ...r };
    Object.keys(n).length ? o[s] = n : delete o[s];
    const a = { ...this._overridesDraft };
    Object.keys(o).length ? a[t] = o : delete a[t], this._overridesDraft = a, this._autoplay.edit(this._draft), this._queue.request(this._draft);
  }
  _resetDeviceOverrides(t) {
    if (!this._overridesDraft[t]) return;
    const e = { ...this._overridesDraft };
    delete e[t], this._overridesDraft = e, this._autoplay.edit(this._draft), this._queue.now(this._draft);
  }
  /** Back arrow: ask first if there are unsaved edits. */
  requestLeave() {
    this.dirty ? this._discardOpen = !0 : this._leave();
  }
  willUpdate(t) {
    var e;
    t.has("view") && this.view && this.view.id !== ((e = this._draft) == null ? void 0 : e.id) && (this._draft = Ae(this.view), this._saved = JSON.stringify(this._draft), this._undoStack = [], this._liveView = null, this._typingField = null, this._slot = 0, this._initOverrides(this.view.id), this._selectedDeviceId = this.initialDeviceId && this.devices.some(
      (i) => i.entry_id === this.initialDeviceId && i.assigned_views.includes(this.view.id)
    ) ? this.initialDeviceId : null, this._autoplay.edit(this._draft), this._queue.now(this._draft));
  }
  connectedCallback() {
    super.connectedCallback(), this._stopMinute = Tt(() => {
      if (document.visibilityState !== "visible") return;
      this._queue.refresh(this._draft);
      const t = this._animation.result;
      t && !t.too_large && this._autoplay.refresh();
    }), this.updateComplete.then(() => {
      const t = this.renderRoot.querySelector(".content");
      t && this._resize.observe(t);
    }), window.addEventListener("keydown", this._onKeyDown);
  }
  disconnectedCallback() {
    var t;
    window.removeEventListener("keydown", this._onKeyDown), this._liveView = null, (t = this._stopMinute) == null || t.call(this), this._queue.dispose(), this._autoplay.dispose(), this._animations.clear(), this._resize.disconnect(), clearTimeout(this._themeTimer), clearTimeout(this._typingTimer), this._themeGeneration += 1, super.disconnectedCallback();
  }
  // ---- edits ---------------------------------------------------------------
  get _slotCount() {
    var t;
    return this._draft.layout === "custom" && ((t = this._draft.custom_slots) != null && t.length) ? this._draft.custom_slots.length : Ge(this.config, this._draft.layout);
  }
  _logicalRects() {
    var e, i;
    if (this._draft.layout === "custom" && ((e = this._draft.custom_slots) != null && e.length))
      return this._draft.custom_slots;
    const t = ((i = this.config.layout_types[this._draft.layout]) == null ? void 0 : i.rects) ?? [[0, 0, 1, 1]];
    return ts(t);
  }
  /**
   * Re-key per-display slot overrides so they follow their widgets when a
   * split, merge or swap moves the slots. Two slots landing on one (a merge)
   * go to the last write, so the caller lists the surviving slot last.
   */
  _remapOverrides(t) {
    const e = {};
    for (const [i, s] of Object.entries(this._overridesDraft)) {
      const r = {};
      for (const n of Object.keys(s).sort((o, a) => Number(a) - Number(o)))
        r[String(t(Number(n)))] = s[n];
      Object.keys(r).length && (e[i] = r);
    }
    this._overridesDraft = e;
  }
  _cloneOverrides() {
    return JSON.parse(JSON.stringify(this._overridesDraft));
  }
  _splitCell(t, e, i = 2) {
    const s = this._logicalRects();
    if (!(e === "h" ? Je(s, t, this._previewWidth, i) : Ke(s, t, this._previewHeight, i))) return;
    this._slot = t;
    const n = i - 1;
    this._edit(is(this._draft, s, t, e, i)), this._remapOverrides((o) => o <= t ? o : o + n);
  }
  _mergePair(t, e) {
    const i = this._logicalRects(), { view: s, selectedSlot: r } = as(this._draft, i, t, e), n = Math.min(t, e), o = Math.max(t, e);
    this._slot = r, this._edit(s), this._remapOverrides((a) => a === o ? n : a < o ? a : a - 1);
  }
  _swapSlots(t, e) {
    this._edit(_i(this._draft, t, e)), this._remapOverrides((i) => i === t ? e : i === e ? t : i);
  }
  _undo() {
    if (!this._undoStack.length) return;
    const t = this._undoStack[this._undoStack.length - 1];
    this._undoStack = this._undoStack.slice(0, -1), this._typingField = null, this._draft = t.view, this._overridesDraft = t.overrides, this._slot = Math.min(this._slot, this._slotCount - 1), this._autoplay.edit(t.view), this._queue.now(t.view), this._tab === "view" && this._scheduleThemeTiles();
  }
  /** A divider drag ended somewhere new: one undo step, then render it. */
  _commitResize({ view: t, before: e }) {
    this._liveView = null, this._typingField = null, this._undoStack = [
      ...this._undoStack.slice(-39),
      { view: Ae(e), overrides: this._cloneOverrides() }
    ], this._draft = t, this._autoplay.edit(t), this._queue.now(t), this._tab === "view" && this._scheduleThemeTiles();
  }
  _edit(t, { render: e = !0, record: i = !0 } = {}) {
    i && this._draft && (this._undoStack = [
      ...this._undoStack.slice(-39),
      { view: Ae(this._draft), overrides: this._cloneOverrides() }
    ], this._typingField = null), this._draft = t, e && (this._autoplay.edit(t), this._queue.request(t)), this._tab === "view" && this._scheduleThemeTiles();
  }
  /**
   * A text edit. One undo step per typing burst, not per keystroke: typing a
   * 40-character name shouldn't push 40 snapshots out of the undo stack.
   */
  _editText(t, e, i = !0) {
    clearTimeout(this._typingTimer);
    const s = this._typingField !== e;
    this._edit(t, { render: i, record: s }), s && (this._typingField = e), this._typingTimer = setTimeout(() => this._typingField = null, 600);
  }
  _select(t) {
    this._slot = Math.max(0, Math.min(t, this._slotCount - 1)), this._changingType = !1, this._tab = "widget";
  }
  _pickType(t) {
    const e = t === "clock" ? { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone } : {};
    this._edit(vi(this._draft, this._slot, t, e)), this._changingType = !1;
  }
  _setLayout(t) {
    const e = { ...this._draft, layout: t };
    t !== "custom" && delete e.custom_slots, this._edit(e), this._slot = Math.min(this._slot, Ge(this.config, t) - 1);
  }
  // ---- save / leave ----------------------------------------------------------
  async _save() {
    if (this._saving) return;
    const t = this._draft, e = JSON.stringify(t) !== this._saved, i = this._allCleanedOverrides(), s = JSON.parse(this._savedOverrides), r = this._assignedDevices.filter(
      (a) => JSON.stringify(i[a.entry_id] ?? {}) !== JSON.stringify(s[a.entry_id] ?? {})
    );
    this._saving = !0;
    const n = [], o = [];
    try {
      if (e)
        try {
          await this.api.updateView(t), this._saved = JSON.stringify(t), this.dispatchEvent(new CustomEvent("saved", { detail: Ae(t) }));
        } catch (a) {
          n.push(L(a));
        }
      for (const a of r) {
        try {
          await this.api.setViewOverrides(
            a.entry_id,
            t.id,
            i[a.entry_id] ?? {}
          );
        } catch (h) {
          o.push(a.name), n.push(L(h));
          continue;
        }
        const l = i[a.entry_id];
        l && Object.keys(l).length ? s[a.entry_id] = l : delete s[a.entry_id];
        const d = {};
        for (const h of this._assignedDevices)
          s[h.entry_id] && (d[h.entry_id] = s[h.entry_id]);
        this._savedOverrides = JSON.stringify(d), this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: !0, composed: !0 }));
      }
      if (n.length) {
        const a = o.length ? ` and ${o.join(", ")}` : "";
        U(this, `Couldn't save "${t.name}"${a}: ${n[0]}`);
      } else
        U(this, `Saved "${t.name}"`);
    } finally {
      this._saving = !1;
    }
  }
  _leave() {
    this._discardOpen = !1, this.dispatchEvent(new CustomEvent("leave"));
  }
  // ---- theme tiles ------------------------------------------------------------
  _scheduleThemeTiles() {
    clearTimeout(this._themeTimer), this._themeTimer = setTimeout(() => void this._renderThemeTiles(), 600);
  }
  /** Render the draft in every theme (lazily, two at a time). */
  async _renderThemeTiles() {
    const t = ++this._themeGeneration, e = this._draft, i = (r) => `${r}|${e.layout}|${JSON.stringify(e.custom_slots ?? null)}|${JSON.stringify(e.widgets)}`, s = Object.keys(this.config.themes).filter((r) => !this._themeTiles.has(i(r)));
    await Be(s, 2, async (r) => {
      if (t === this._themeGeneration)
        try {
          const n = await this.api.render({ ...e, theme: r });
          if (t !== this._themeGeneration) return;
          this._themeTiles = new Map(this._themeTiles).set(i(r), We(n.image));
        } catch {
        }
    });
  }
  _themeTile(t) {
    const e = this._draft;
    return this._themeTiles.get(
      `${t}|${e.layout}|${JSON.stringify(e.custom_slots ?? null)}|${JSON.stringify(e.widgets)}`
    );
  }
  // ---- render -----------------------------------------------------------------
  render() {
    if (!this._draft) return u;
    const t = this._width < 900, e = this._cellProblems();
    return c`
      <div class="toolbar editor-header">
        <ha-icon-button .path=${z.back} label="Back" @click=${() => this.requestLeave()}></ha-icon-button>
        <input
          class="title-input"
          aria-label="View name"
          .value=${this._draft.name}
          @input=${(i) => this._editText(
      { ...this._draft, name: i.target.value },
      "title",
      !1
    )}
        />
        ${this.dirty ? c`<span class="unsaved" title="Unsaved changes"
              ><span class="dot"></span><span class="unsaved-text">Unsaved changes</span></span
            >` : u}
        <ha-button
          appearance="plain"
          size="s"
          ?disabled=${!this._undoStack.length || !!this._selectedDeviceId}
          title=${this._selectedDeviceId ? "Switch to Shared to undo changes to the view" : "Undo last change (⌘Z)"}
          @click=${this._undo}
          >Undo</ha-button
        >
        <ha-button
          variant="brand"
          appearance="accent"
          ?disabled=${!this.dirty || this._saving}
          .loading=${this._saving}
          @click=${this._save}
          >${this._saving ? "Saving…" : "Save"}</ha-button
        >
      </div>
      <div class="content ${t ? "narrow" : "wide"}">
        <div class="layout">
          <div class="stage">${this._renderStage(t, e)}</div>
          <div class="inspector">${this._renderInspector(e)}</div>
        </div>
      </div>
      ${this._discardOpen ? c`<gm-dialog open heading="Discard unsaved changes?" @cancel=${() => this._discardOpen = !1}>
            Your edits to "${this._draft.name}" haven't been saved.
            <ha-button slot="actions" appearance="plain" @click=${() => this._discardOpen = !1}>Keep editing</ha-button>
            <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._leave()}>Discard</ha-button>
          </gm-dialog>` : u}
    `;
  }
  _screenSize(t) {
    if (t) {
      const e = Math.min(400, window.innerHeight * 0.42);
      return Math.round(Math.max(160, Math.min(this._width * 0.8, e)));
    }
    return this._width >= 1100 ? 480 : 360;
  }
  _rects() {
    var r, n, o, a;
    const t = this._slotCount, e = (l) => Rt(l.slice(0, t), this._previewWidth, this._previewHeight), i = this._liveView;
    if (i && i.layout === "custom" && ((r = i.custom_slots) != null && r.length))
      return e(i.custom_slots);
    const s = (n = this._preview.result) == null ? void 0 : n.slots;
    return s && s.length === t ? s.map(([l, d, h, p]) => [l / 240, d / 240, (h - l) / 240, (p - d) / 240]) : this._draft.layout === "custom" && ((o = this._draft.custom_slots) != null && o.length) ? e(this._draft.custom_slots) : (((a = this.config.layout_types[this._draft.layout]) == null ? void 0 : a.rects) ?? []).slice(0, t);
  }
  _slotName(t) {
    const e = ee(this._draft, t), i = e != null && e.type ? this.config.widget_types[e.type] : void 0, s = i ? [i.name, e == null ? void 0 : e.label].filter(Boolean).join(", ") : "Empty";
    return `Slot ${t + 1}: ${s}`;
  }
  /** What the last still found wrong with each cell, phrased for the editor. */
  _cellProblems() {
    var t;
    return Xi((t = this._preview.result) == null ? void 0 : t.problems, (e) => {
      var s;
      const i = (s = ee(this._draft, e)) == null ? void 0 : s.type;
      return {
        schema: i ? this.config.widget_types[i] : void 0,
        entityName: (r) => {
          var o;
          const n = (o = this.hass.states[r]) == null ? void 0 : o.attributes.friendly_name;
          return typeof n == "string" && n ? n : void 0;
        }
      };
    });
  }
  /** The selected cell's problems, one alert per severity. */
  _renderProblems(t) {
    return t != null && t.length ? ["warning", "info"].map((e) => {
      const i = t.filter((s) => s.severity === e);
      return i.length ? c`<ha-alert class="cell-problems" alert-type=${e}>
        ${i.length === 1 ? i[0].text : c`<ul>
              ${i.map((s) => c`<li>${s.text}</li>`)}
            </ul>`}
      </ha-alert>` : u;
    }) : u;
  }
  /** The "Animated" badge while the GIF plays, and the state for screen readers. */
  _renderAnimationState() {
    var i;
    if (!((i = this._preview.result) != null && i.animatable)) return u;
    const { result: t, loading: e } = this._animation;
    return c`
      ${t != null && t.animated ? c`<span class="anim-badge" aria-hidden="true"
            ><ha-svg-icon .path=${z.play}></ha-svg-icon>Animated</span
          >` : u}
      <span class="sr-only" aria-live="polite">${Bi(e, !!(t != null && t.animated))}</span>
    `;
  }
  /** What the display does with the animation, only when it matters. */
  _renderAnimationAlerts() {
    var r;
    const { result: t, loading: e, error: i } = this._animation;
    if (!((r = this._preview.result) != null && r.animatable)) return u;
    const s = qi(this.devices, this._draft.id, this.hass.states);
    return c`
      ${i && !e ? c`<ha-alert alert-type="error" title="Animation failed">
            ${i}
            <ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>
          </ha-alert>` : u}
      ${t && t.animatable && !t.animated ? c`<ha-alert alert-type="warning">
            ${t.too_large && t.gif_bytes !== null ? `The animation is ${vt(t.gif_bytes)}, over the display's ${vt(t.max_bytes)} upload limit, so the display shows this still frame instead. A shorter loop or less movement makes it smaller.` : "The animation couldn't be rendered, so the display shows this still frame instead."}
            ${t.too_large ? u : c`<ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>`}
          </ha-alert>` : u}
      ${s.length ? c`<ha-alert alert-type="info">
            Animations are off on ${s.join(", ")}, so ${s.length === 1 ? "it shows" : "they show"}
            this view as a still. Turn on the Animations switch to play it there.
          </ha-alert>` : u}
    `;
  }
  _renderDisplayScope() {
    const t = this._assignedDevices;
    if (!t.length) return u;
    if (t.length > As) {
      const e = [
        { value: Ve, label: "Shared (all displays)" },
        ...t.map((r) => {
          const n = Object.keys(this._cleanedOverrides(r.entry_id)).length;
          return {
            value: r.entry_id,
            label: n ? `${r.name} · customized` : r.name
          };
        })
      ], i = e.map((r) => r.value), s = this._selectedDeviceId ?? Ve;
      return c`<ha-select
        class="scope-select"
        label="Display"
        .value=${s}
        .options=${e}
        @selected=${(r) => {
        const n = et(r.detail, i);
        n && n !== s && this._selectDevice(n === Ve ? null : n);
      }}
        @closed=${(r) => r.stopPropagation()}
      >
        ${e.map((r) => c`<mwc-list-item value=${r.value}>${r.label}</mwc-list-item>`)}
      </ha-select>`;
    }
    return c`<div class="display-scope" role="radiogroup" aria-label="Display scope">
      <button
        type="button"
        role="radio"
        aria-checked=${this._selectedDeviceId === null ? "true" : "false"}
        class="reset scope-pill ${this._selectedDeviceId === null ? "active" : ""}"
        @click=${() => this._selectDevice(null)}
      >
        Shared
      </button>
      ${t.map((e) => {
      const i = this._selectedDeviceId === e.entry_id, s = Object.keys(this._cleanedOverrides(e.entry_id)).length > 0;
      return c`<button
          type="button"
          role="radio"
          aria-checked=${i ? "true" : "false"}
          class="reset scope-pill ${i ? "active" : ""}"
          @click=${() => this._selectDevice(e.entry_id)}
        >
          <ha-icon icon="mdi:monitor"></ha-icon>
          <span class="ellipsis">${e.name}</span>
          ${s ? c`<span class="scope-dot" title="Customized"></span>` : u}
        </button>`;
    })}
    </div>`;
  }
  _renderCellLayoutControls() {
    if (this._draft.layout !== "custom") return u;
    const t = ls(this._logicalRects(), this.devices, this._draft.id);
    return t.length ? c`<ha-alert alert-type="warning">
      Some cells in this custom layout are under ${we}×${ke} px on
      ${t.join(", ")} and may look cramped there.
    </ha-alert>` : u;
  }
  _renderStage(t, e) {
    var a;
    const i = this._screenSize(t), s = yi(this._draft, this._slotCount), r = this._animationUrl || this._stillUrl, n = this._draft.widgets.every((l) => !l.type), o = this._selectedDeviceId ? this._cleanedOverrides(this._selectedDeviceId) : {};
    return c`
      <div class="stage-inner">
        ${this._renderDisplayScope()}
        <gm-screen
          .src=${r}
          .size=${i}
          img-class="preview-image"
          alt="Preview of ${this._draft.name}"
          ?busy=${this._preview.loading || this._animation.loading}
        >
          <gm-layout-overlay
            .draft=${this._draft}
            .logicalRects=${this._logicalRects()}
            .rects=${this._rects()}
            .slotNames=${Array.from({ length: this._slotCount }, (l, d) => this._slotName(d))}
            .problems=${e}
            .overrides=${o}
            .selected=${this._slot}
            .count=${this._slotCount}
            .selectedDeviceId=${this._selectedDeviceId}
            .selectedDeviceName=${((a = this._selectedDevice) == null ? void 0 : a.name) ?? ""}
            .previewWidth=${this._previewWidth}
            .previewHeight=${this._previewHeight}
            @select-slot=${(l) => this._select(l.detail.slot)}
            @swap-slots=${(l) => {
      this._swapSlots(l.detail.from, l.detail.to), this._slot = l.detail.to;
    }}
            @split-slot=${(l) => this._splitCell(l.detail.slot, l.detail.axis, l.detail.parts)}
            @merge-slots=${(l) => this._mergePair(l.detail.keep, l.detail.drop)}
            @resize-preview=${(l) => {
      this._liveView = l.detail.view;
    }}
            @resize-commit=${(l) => this._commitResize(l.detail)}
          ></gm-layout-overlay>
          ${this._renderAnimationState()}
          <div slot="empty" class="screen-empty">
            ${this._preview.error ? u : c`<ha-spinner size="s"></ha-spinner>`}
          </div>
        </gm-screen>
        ${this._renderAnimationAlerts()}
        ${this._renderCellLayoutControls()}
        <div class="stage-caption">
          ${n ? c`<p><strong>Pick a cell to add a widget.</strong></p>
                <p class="muted">An empty view shows a clock on the display.</p>` : c`<p class="muted">
                ${t ? "Tap" : "Click"} a cell to edit it${t ? "" : ", drag one onto another to swap"}.
              </p>`}
        </div>
        ${this._preview.error ? c`<ha-alert alert-type="error" title="Preview failed">
              ${this._preview.error}
              <ha-button slot="action" appearance="plain" size="s" @click=${() => this._queue.now(this._draft)}>Retry</ha-button>
            </ha-alert>` : u}
        ${s.length ? c`<ha-alert alert-type="warning">
              ${V(s.length, "widget")} ${s.length === 1 ? "doesn't" : "don't"} fit
              this layout and ${s.length === 1 ? "is" : "are"} hidden.
              <ha-button
                slot="action"
                appearance="plain"
                size="s"
                @click=${() => this._edit(bi(this._draft, this._slotCount))}
                >Remove hidden widgets</ha-button
              >
            </ha-alert>` : u}
      </div>
    `;
  }
  _renderInspector(t) {
    const e = (i, s) => c`<button
      role="tab"
      class="reset tab ${this._tab === i ? "active" : ""}"
      aria-selected=${this._tab === i ? "true" : "false"}
      @click=${() => {
      this._tab = i, i === "view" && this._scheduleThemeTiles();
    }}
    >
      ${s}
    </button>`;
    return c`
      <ha-card outlined>
        <div class="tabs" role="tablist">
          ${e("widget", `Slot ${this._slot + 1}`)} ${e("view", "Layout & theme")}
        </div>
        <div class="panel" role="tabpanel">
          ${this._tab === "widget" ? this._renderWidgetTab(t) : this._renderViewTab()}
        </div>
      </ha-card>
    `;
  }
  _renderWidgetTab(t) {
    const e = ee(this._draft, this._slot), i = e != null && e.type ? this.config.widget_types[e.type] : void 0;
    if (this._selectedDevice)
      return this._renderDisplayOverrideTab(this._selectedDevice, e, i, t);
    if (!(e != null && e.type) || !i || this._changingType) {
      const s = this._changingType ? void 0 : t.get(this._slot);
      return c`${this._renderProblems(s)}${this._renderPicker(e == null ? void 0 : e.type)}`;
    }
    return this._renderWidget(e, i, t);
  }
  _renderDisplayOverrideTab(t, e, i, s) {
    var g;
    const r = this._slot, o = (this._overridesDraft[t.entry_id] ?? {})[String(r)] ?? {}, a = Object.keys(this._cleanedOverrides(t.entry_id)).length > 0, l = !!(o.entity_id || o.label), d = (e == null ? void 0 : e.entity_id) || (typeof ((g = e == null ? void 0 : e.options) == null ? void 0 : g.entity_id) == "string" ? e.options.entity_id : void 0), h = !!(i != null && i.needs_entity) || !!d || (e == null ? void 0 : e.type) === "html" || (e == null ? void 0 : e.type) === "text", p = (i == null ? void 0 : i.uses_label) !== !1;
    return c`
      <div class="override-banner">
        <div class="override-banner-text">
          <strong>${t.name}</strong>
          <span class="muted">Overrides apply to this display only. Leave blank to inherit from the shared view.</span>
        </div>
        ${a ? c`<ha-button
              size="s"
              appearance="plain"
              @click=${() => this._resetDeviceOverrides(t.entry_id)}
              >Reset all</ha-button
            >` : u}
      </div>
      ${this._renderProblems(s.get(r))}
      ${this._renderMiniMap()}
      ${!(e != null && e.type) || !i ? c`<p class="muted">
            This slot is empty. Switch back to <strong>Shared</strong> to add a widget.
          </p>` : c`
            <div class="widget-head">
              ${this._badge(i)}
              <div class="widget-title">
                <strong>${i.name}</strong>
                <span class="muted">Slot ${r + 1} · ${t.name}</span>
              </div>
              ${l ? c`<ha-button
                    size="s"
                    appearance="plain"
                    @click=${() => this._setSlotOverride(t.entry_id, r, {
      entity_id: void 0,
      label: void 0
    })}
                    >Reset slot</ha-button
                  >` : u}
            </div>
            ${h ? c`<ha-selector
                  class="entity-field"
                  .hass=${this.hass}
                  .selector=${{
      entity: i.entity_domains ? { domain: i.entity_domains } : {}
    }}
                  .value=${o.entity_id ?? ""}
                  .label=${d ? `Entity (default: ${d})` : "Entity"}
                  .required=${!1}
                  @value-changed=${(v) => this._setSlotOverride(t.entry_id, r, {
      entity_id: v.detail.value || void 0
    })}
                ></ha-selector>` : u}
            ${p ? c`<ha-input
                  class="label-input"
                  label=${e.label ? `Label (default: ${e.label})` : "Label override"}
                  hint="Optional. Supports templates like {{ display.area_name }}."
                  .value=${o.label ?? ""}
                  @input=${(v) => this._setSlotOverride(t.entry_id, r, {
      label: v.target.value || void 0
    })}
                ></ha-input>` : u}
          `}
    `;
  }
  _badge(t, e = 40) {
    const i = mt[(t == null ? void 0 : t.category) ?? "custom"] ?? mt.custom;
    return c`<span class="icon-badge" style="--size:${e}px;--badge-color:${i}"
      ><ha-icon .icon=${(t == null ? void 0 : t.icon) ?? "mdi:widgets"}></ha-icon
    ></span>`;
  }
  _renderPicker(t) {
    const e = Object.entries(this.config.widget_types), i = St.map((d) => ({
      category: d,
      items: e.filter(([, h]) => (h.category ?? "custom") === d)
    })).filter((d) => d.items.length), s = e.filter(([, d]) => d.category && !St.includes(d.category));
    s.length && i.push({ category: "custom", items: s });
    const [, , r, n] = this._rects()[this._slot] ?? [0, 0, 1, 1], [o, a] = [r * 240, n * 240], l = us(Ut(o, a));
    return c`
      <div class="picker-head">
        <div>
          <h3>${t ? "Change widget" : `Add a widget to slot ${this._slot + 1}`}</h3>
          <p class="muted">${t ? "The entity and label carry over." : "Pick what this cell shows."}</p>
        </div>
        ${t ? c`<ha-button appearance="plain" @click=${() => this._changingType = !1}>Cancel</ha-button>` : u}
      </div>
      ${i.map(
      (d) => c`<div class="group">
          <div class="group-title">${Ai[d.category] ?? "Other"}</div>
          <div class="tiles">
            ${d.items.map(
        ([h, p]) => c`<button
                class="reset tile focus-ring ${h === t ? "current" : ""}"
                aria-label=${p.name}
                @click=${() => this._pickType(h)}
              >
                ${this._renderTilePreview(h, p, o, a, l)}
                <span class="tile-text">
                  <span class="tile-name">${p.name}</span>
                  <span class="tile-desc">${p.description ?? ""}</span>
                </span>
              </button>`
      )}
          </div>
        </div>`
    )}
    `;
  }
  _renderTilePreview(t, e, i, s, r) {
    const n = ps(this.previews.url, this.previews.version, t, i, s), o = n && !this._brokenPreviews.has(n);
    return c`<span class="tile-preview">
      ${o ? c`<img
            src=${n}
            alt=""
            loading="lazy"
            style=${r ? `aspect-ratio:${r[0]}/${r[1]}` : ""}
            @error=${() => this._brokenPreviews = new Set(this._brokenPreviews).add(n)}
          />` : this._badge(e, 40)}
    </span>`;
  }
  _renderMiniMap() {
    const t = this._rects();
    if (t.length < 2) return u;
    const e = !!this._selectedDeviceId;
    return c`<div class="position">
      <span class="caption">Position</span>
      <div class="minimap" role="group" aria-label="Move to slot">
        ${t.map(
      ([i, s, r, n], o) => c`<button
            class="reset mini ${o === this._slot ? "here" : ""}"
            style="left:${i * 100}%;top:${s * 100}%;width:${r * 100}%;height:${n * 100}%"
            aria-label=${o === this._slot ? `Slot ${o + 1} (here)` : e ? `Select slot ${o + 1}` : `Move to slot ${o + 1}`}
            title=${o === this._slot ? "Here" : e ? `Slot ${o + 1}` : `Move to slot ${o + 1} (swaps)`}
            @click=${() => {
        if (o !== this._slot) {
          if (e) {
            this._select(o);
            return;
          }
          this._swapSlots(this._slot, o), this._slot = o;
        }
      }}
          ></button>`
    )}
      </div>
    </div>`;
  }
  _renderWidget(t, e, i) {
    var r;
    const s = this._slot;
    return c`
      <div class="widget-head">
        ${this._badge(e)}
        <div class="grow">
          <h3>${e.name}</h3>
          <p class="muted ellipsis">${e.description ?? ""}</p>
        </div>
        <ha-button appearance="plain" size="s" @click=${() => this._changingType = !0}>Change</ha-button>
        <gm-menu
          .items=${[{ key: "clear", label: "Clear slot", icon: "mdi:close-circle-outline", danger: !0 }]}
          @action=${() => this._edit(fi(this._draft, s))}
        ></gm-menu>
      </div>
      ${this._renderProblems(i.get(s))}
      ${this._renderMiniMap()}
      ${e.needs_entity ? c`<ha-selector
            class="entity-field"
            .hass=${this.hass}
            .selector=${{ entity: e.entity_domains ? { domain: e.entity_domains } : {} }}
            .value=${t.entity_id ?? ""}
            .label=${"Entity"}
            .required=${!0}
            @value-changed=${(n) => this._edit(Fe(this._draft, s, { entity_id: n.detail.value || void 0 }))}
          ></ha-selector>` : u}
      ${e.uses_label === !1 ? u : c`<ha-input
            class="label-input"
            label="Label"
            hint="Optional. Supports templates."
            .value=${t.label ?? ""}
            @input=${(n) => this._editText(
      Fe(this._draft, s, { label: n.target.value }),
      `label:${s}`
    )}
          ></ha-input>`}
      ${(r = e.options) != null && r.length ? c`<gm-widget-options
            .hass=${this.hass}
            .schema=${e}
            .widget=${t}
            @option-change=${(n) => this._edit(mi(this._draft, s, n.detail.key, n.detail.value))}
          ></gm-widget-options>` : u}
    `;
  }
  _renderViewTab() {
    const t = Object.entries(this.config.layout_types);
    return c`
      <div class="group">
        <div class="group-title">Layout</div>
        <div class="layout-tiles" role="radiogroup" aria-label="Layout">
          ${t.map(
      ([e, i]) => c`<button
              class="reset layout-tile focus-ring ${this._draft.layout === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.layout === e ? "true" : "false"}
              aria-label=${i.name}
              title="${i.name} · ${V(i.slots, "slot")}"
              @click=${() => this._setLayout(e)}
            >
              <svg viewBox="0 0 1 1" aria-hidden="true">
                ${i.rects.map(
        ([s, r, n, o]) => ti`<rect x=${s + 0.01} y=${r + 0.01} width=${Math.max(n - 0.02, 0.01)} height=${Math.max(o - 0.02, 0.01)} rx="0.04"></rect>`
      )}
              </svg>
              <span class="tile-name">${i.name}</span>
              <span class="tile-desc">${V(i.slots, "slot")}</span>
            </button>`
    )}
        </div>
      </div>
      <div class="group">
        <div class="group-title">Theme</div>
        <div class="theme-tiles" role="radiogroup" aria-label="Theme">
          ${Object.entries(this.config.themes).map(([e, i]) => {
      const s = this._themeTile(e);
      return c`<button
              class="reset theme-tile focus-ring ${this._draft.theme === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.theme === e ? "true" : "false"}
              aria-label=${i}
              @click=${() => this._edit({ ...this._draft, theme: e })}
            >
              ${s ? c`<img src=${s} alt="" />` : c`<span class="skeleton"></span>`}
              <span class="tile-name">${i}</span>
            </button>`;
    })}
        </div>
      </div>
    `;
  }
};
w.styles = [
  $e,
  B`
      :host {
        display: flex;
        flex-direction: column;
        height: 100%;
      }
      .toolbar {
        display: flex;
        align-items: center;
        gap: 8px;
        height: var(--header-height, 56px);
        padding: 0 12px 0 4px;
        flex: none;
        background: var(--app-header-background-color, var(--primary-background-color));
        color: var(--app-header-text-color, var(--primary-text-color));
        border-bottom: var(--app-header-border-bottom, 1px solid var(--divider-color));
      }
      .title-input {
        flex: 1;
        min-width: 0;
        font: inherit;
        font-size: 20px;
        line-height: 28px;
        color: inherit;
        background: transparent;
        border: 0;
        border-bottom: 2px solid transparent;
        padding: 4px 4px 2px;
        border-radius: 4px 4px 0 0;
      }
      .title-input:hover {
        border-bottom-color: var(--divider-color);
      }
      .title-input:focus {
        outline: none;
        border-bottom-color: var(--primary-color);
        background: var(--secondary-background-color);
      }
      .unsaved {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        font-size: 13px;
        color: var(--secondary-text-color);
        white-space: nowrap;
      }
      .dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--warning-color, #ffa600);
      }
      .content {
        flex: 1;
        overflow: auto;
      }
      .layout {
        max-width: 1280px;
        margin: 0 auto;
        padding: 24px;
        display: grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap: 32px;
        align-items: start;
      }
      .narrow .layout {
        grid-template-columns: minmax(0, 1fr);
        padding: 0 12px 24px;
        gap: 12px;
      }
      .narrow .unsaved-text {
        display: none;
      }
      .stage {
        position: sticky;
        top: 24px;
      }
      .narrow .stage {
        top: 0;
        z-index: 2;
        margin: 0 -12px;
        padding: 12px 12px 8px;
        background: var(--primary-background-color);
        border-bottom: 1px solid var(--divider-color);
      }
      .stage-inner {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 12px;
      }
      .wide .stage-inner {
        align-items: flex-start;
      }
      .stage-inner ha-alert {
        width: 100%;
        max-width: 528px;
      }
      .anim-badge {
        position: absolute;
        left: 6px;
        top: 6px;
        z-index: 2;
        display: flex;
        align-items: center;
        gap: 2px;
        padding: 1px 6px 1px 3px;
        border-radius: 9px;
        font-size: 11px;
        line-height: 16px;
        color: #fff;
        background: rgba(0, 0, 0, 0.55);
        pointer-events: none;
        --mdc-icon-size: 12px;
      }
      .sr-only {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }
      .stage-caption {
        text-align: center;
        font-size: 14px;
        line-height: 20px;
      }
      .wide .stage-caption {
        text-align: left;
      }
      .narrow .stage-caption {
        display: none;
      }
      .cell-problems ul {
        margin: 0;
        padding-inline-start: 18px;
      }
      .cell-problems li + li {
        margin-top: 4px;
      }
      .screen-empty {
        display: flex;
        align-items: center;
        justify-content: center;
      }
      ha-card {
        overflow: hidden;
      }
      .tabs {
        display: flex;
        border-bottom: 1px solid var(--divider-color);
        padding: 0 8px;
      }
      .tab {
        position: relative;
        padding: 14px 16px;
        font-size: 14px;
        font-weight: 500;
        color: var(--secondary-text-color);
      }
      .tab.active {
        color: var(--primary-color);
      }
      .tab.active::after {
        content: "";
        position: absolute;
        left: 12px;
        right: 12px;
        bottom: 0;
        height: 3px;
        border-radius: 3px 3px 0 0;
        background: var(--primary-color);
      }
      .panel {
        display: flex;
        flex-direction: column;
        gap: 20px;
        padding: 20px;
      }
      .narrow .panel {
        padding: 16px;
      }
      h3 {
        font-size: 16px;
        font-weight: 500;
        line-height: 24px;
      }
      .muted {
        font-size: 13px;
      }
      .picker-head,
      .widget-head {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .picker-head > div {
        flex: 1;
      }
      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }
      .group-title,
      .caption {
        font-size: 12px;
        font-weight: 500;
        letter-spacing: 0.04em;
        text-transform: uppercase;
        color: var(--secondary-text-color);
      }
      .tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
        gap: 10px;
      }
      .tile {
        display: flex;
        flex-direction: column;
        align-items: stretch;
        gap: 8px;
        padding: 8px 8px 10px;
        border: 1px solid var(--divider-color);
        border-radius: 12px;
        background: var(--card-background-color);
        text-align: left;
        transition: background 0.12s, border-color 0.12s;
      }
      /* A little screen: the widget as it renders in a cell this size. */
      .tile-preview {
        display: flex;
        align-items: center;
        justify-content: center;
        height: 104px;
        padding: 6px;
        border-radius: 8px;
        background: #000;
        box-sizing: border-box;
      }
      .tile-preview img {
        display: block;
        max-width: 100%;
        max-height: 100%;
        border-radius: 4px;
      }
      .tile .tile-text {
        padding: 0 4px;
      }
      .tile:hover {
        background: var(--secondary-background-color);
      }
      .tile.current,
      .layout-tile.current,
      .theme-tile.current {
        border-color: var(--primary-color);
        box-shadow: inset 0 0 0 1px var(--primary-color);
        background: var(--gm-tint);
      }
      .tile-text {
        display: flex;
        flex-direction: column;
        min-width: 0;
      }
      .tile-name {
        font-size: 14px;
        font-weight: 500;
        color: var(--primary-text-color);
      }
      .tile-desc {
        font-size: 12px;
        line-height: 16px;
        color: var(--secondary-text-color);
      }
      .position {
        display: flex;
        align-items: center;
        gap: 12px;
      }
      .minimap {
        position: relative;
        width: 64px;
        height: 64px;
        border-radius: 8px;
        background: var(--gm-bezel);
      }
      .mini {
        position: absolute;
        padding: 0;
        border: 2px solid var(--gm-bezel);
        border-radius: 5px;
        background: rgba(255, 255, 255, 0.22);
        cursor: pointer;
      }
      .mini:hover {
        background: rgba(255, 255, 255, 0.45);
      }
      .mini.here {
        background: var(--primary-color);
        cursor: default;
      }
      .entity-field,
      .label-input {
        display: block;
      }
      .layout-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
        gap: 8px;
      }
      .layout-tile,
      .theme-tile {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 6px;
        padding: 10px 6px 8px;
        border: 1px solid var(--divider-color);
        border-radius: 12px;
        text-align: center;
      }
      .layout-tile:hover,
      .theme-tile:hover {
        background: var(--secondary-background-color);
      }
      .layout-tile svg {
        width: 44px;
        height: 44px;
        border-radius: 6px;
        background: var(--gm-bezel);
        padding: 2px;
      }
      .layout-tile rect {
        fill: rgba(255, 255, 255, 0.55);
      }
      .layout-tile.current rect {
        fill: var(--primary-color);
      }
      .layout-tile .tile-name {
        font-size: 12px;
        line-height: 16px;
      }
      .layout-tile .tile-desc {
        font-size: 11px;
      }
      .theme-tiles {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(104px, 1fr));
        gap: 8px;
      }
      .theme-tile img,
      .theme-tile .skeleton {
        display: block;
        width: 100%;
        aspect-ratio: 1;
        border-radius: 6px;
        background-color: #000;
      }
      .theme-tile .tile-name {
        font-size: 12px;
      }
      .display-scope {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 6px;
        max-width: 100%;
      }
      .scope-select {
        width: min(100%, 340px);
      }
      .scope-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        max-width: 180px;
        padding: 6px 12px;
        border-radius: 999px;
        border: 1px solid var(--divider-color);
        background: var(--card-background-color);
        color: var(--secondary-text-color);
        font-size: 13px;
        font-weight: 500;
        --mdc-icon-size: 16px;
        transition: border-color 0.12s, background 0.12s, color 0.12s;
      }
      .scope-pill:hover {
        border-color: var(--primary-color);
        color: var(--primary-text-color);
      }
      .scope-pill.active {
        border-color: var(--primary-color);
        background: color-mix(in srgb, var(--primary-color) 16%, transparent);
        color: var(--primary-color);
      }
      .scope-dot {
        flex: none;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--primary-color);
      }
      .override-banner {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 10px 12px;
        border-radius: 10px;
        border: 1px solid color-mix(in srgb, var(--primary-color) 35%, var(--divider-color));
        background: color-mix(in srgb, var(--primary-color) 10%, transparent);
        font-size: 12px;
        line-height: 1.4;
      }
      .override-banner-text {
        display: flex;
        flex-direction: column;
        gap: 2px;
      }
      .override-banner ha-button {
        flex: none;
        white-space: nowrap;
      }
    `
];
k([
  _({ attribute: !1 })
], w.prototype, "hass", 2);
k([
  _({ attribute: !1 })
], w.prototype, "config", 2);
k([
  _({ attribute: !1 })
], w.prototype, "api", 2);
k([
  _({ attribute: !1 })
], w.prototype, "view", 2);
k([
  _({ attribute: !1 })
], w.prototype, "devices", 2);
k([
  _({ attribute: !1 })
], w.prototype, "initialDeviceId", 2);
k([
  _({ attribute: !1 })
], w.prototype, "previews", 2);
k([
  m()
], w.prototype, "_draft", 2);
k([
  m()
], w.prototype, "_saved", 2);
k([
  m()
], w.prototype, "_slot", 2);
k([
  m()
], w.prototype, "_tab", 2);
k([
  m()
], w.prototype, "_changingType", 2);
k([
  m()
], w.prototype, "_brokenPreviews", 2);
k([
  m()
], w.prototype, "_saving", 2);
k([
  m()
], w.prototype, "_discardOpen", 2);
k([
  m()
], w.prototype, "_preview", 2);
k([
  m()
], w.prototype, "_animation", 2);
k([
  m()
], w.prototype, "_themeTiles", 2);
k([
  m()
], w.prototype, "_width", 2);
k([
  m()
], w.prototype, "_selectedDeviceId", 2);
k([
  m()
], w.prototype, "_overridesDraft", 2);
k([
  m()
], w.prototype, "_savedOverrides", 2);
k([
  m()
], w.prototype, "_previewWidth", 2);
k([
  m()
], w.prototype, "_previewHeight", 2);
k([
  m()
], w.prototype, "_undoStack", 2);
w = k([
  J("gm-view-editor")
], w);
var Os = Object.defineProperty, Ms = Object.getOwnPropertyDescriptor, C = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ms(e, i) : e, n = t.length - 1, o; n >= 0; n--)
    (o = t[n]) && (r = (s ? o(e, i, r) : o(r)) || r);
  return s && r && Os(e, i, r), r;
};
const qe = (t) => JSON.stringify([t.layout, t.theme, t.widgets]), Cs = 3e4;
let O = class extends N {
  constructor() {
    super(...arguments), this.narrow = !1, this._config = null, this._views = [], this._devices = [], this._loadError = null, this._editing = null, this._editingDeviceId = null, this._thumbs = /* @__PURE__ */ new Map(), this._failedThumbs = /* @__PURE__ */ new Set(), this._createOpen = !1, this._newName = "", this._creating = !1, this._createError = null, this._deleting = null, this._width = 1200, this._api = new ui(() => this.hass), this._thumbKeys = /* @__PURE__ */ new Map(), this._watched = /* @__PURE__ */ new Map(), this._thumbsRefreshing = !1, this._resize = new ResizeObserver((t) => {
      var e;
      this._width = ((e = t[0]) == null ? void 0 : e.contentRect.width) ?? this._width;
    }), this._warnBeforeUnload = (t) => {
      var e;
      (e = this._editor) != null && e.dirty && t.preventDefault();
    }, this._onVisible = () => {
      document.visibilityState === "visible" && (this._refreshDevices(), this._refreshThumbs());
    };
  }
  // ---- lifecycle -----------------------------------------------------------------
  connectedCallback() {
    super.connectedCallback(), window.addEventListener("beforeunload", this._warnBeforeUnload), document.addEventListener("visibilitychange", this._onVisible), this._resize.observe(this), this._stopMinute = Tt(() => this._refreshThumbs());
  }
  disconnectedCallback() {
    var t;
    window.removeEventListener("beforeunload", this._warnBeforeUnload), document.removeEventListener("visibilitychange", this._onVisible), this._resize.disconnect(), clearTimeout(this._devicesTimer), (t = this._stopMinute) == null || t.call(this), clearInterval(this._recheck), this._recheck = void 0, super.disconnectedCallback();
  }
  firstUpdated() {
    this._load();
  }
  willUpdate(t) {
    var e, i;
    if (t.has("hass") && this.hass) {
      let s = !1;
      for (const r of this._devices)
        for (const n of [(e = r.entities) == null ? void 0 : e.preview, (i = r.entities) == null ? void 0 : i.display]) {
          if (!n) continue;
          const o = this.hass.states[n];
          this._watched.has(n) && this._watched.get(n) !== o && (s = !0), this._watched.set(n, o);
        }
      s && this._refreshDevices();
    }
  }
  updated(t) {
    t.has("_devices") && this._syncRecheck();
  }
  /** Re-check devices/list periodically, only while a display isn't loaded. */
  _syncRecheck() {
    const t = this.isConnected && Mi(this._devices);
    t && !this._recheck ? this._recheck = setInterval(() => {
      document.visibilityState === "visible" && this._refreshDevices();
    }, Cs) : !t && this._recheck && (clearInterval(this._recheck), this._recheck = void 0);
  }
  get _editor() {
    var t;
    return ((t = this.renderRoot) == null ? void 0 : t.querySelector("gm-view-editor")) ?? null;
  }
  // ---- data ------------------------------------------------------------------------
  async _load() {
    try {
      const [t, e, i] = await Promise.all([
        this._api.config(),
        this._api.views(),
        this._api.devices()
      ]);
      this._config = t, this._views = e, this._devices = i, this._loadError = null, this._renderThumbs();
    } catch (t) {
      this._loadError = L(t);
    }
  }
  _refreshDevices() {
    clearTimeout(this._devicesTimer), this._devicesTimer = setTimeout(async () => {
      try {
        this._devices = await this._api.devices();
      } catch {
      }
    }, 300);
  }
  /** Render thumbnails for views that are new or changed (3 at a time). */
  async _renderThumbs() {
    const t = this._views.filter((e) => this._thumbKeys.get(e.id) !== qe(e));
    for (const e of t) this._thumbKeys.set(e.id, qe(e));
    await Be(t, 3, async (e) => {
      try {
        const i = await this._api.render(e);
        if (this._thumbs = new Map(this._thumbs).set(e.id, We(i.image)), this._failedThumbs.has(e.id)) {
          const s = new Set(this._failedThumbs);
          s.delete(e.id), this._failedThumbs = s;
        }
      } catch {
        this._failedThumbs = new Set(this._failedThumbs).add(e.id);
      }
    });
  }
  /**
   * Re-render every thumbnail in place (each keeps its image until the new
   * one arrives). Only while the list is on screen and the tab visible.
   */
  _refreshThumbs() {
    document.visibilityState !== "visible" || this._editing || this._thumbsRefreshing || (this._thumbsRefreshing = !0, Be([...this._views], 3, async (t) => {
      const e = qe(t);
      try {
        const i = await this._api.render(t);
        this._thumbKeys.get(t.id) === e && (this._thumbs = new Map(this._thumbs).set(t.id, We(i.image)));
      } catch {
      }
    }).finally(() => this._thumbsRefreshing = !1));
  }
  // ---- view actions -------------------------------------------------------------------
  _openCreate() {
    this._newName = Di(this._views), this._createError = null, this._createOpen = !0, this.updateComplete.then(
      () => {
        var t;
        return (t = this.renderRoot.querySelector(".create-view-name")) == null ? void 0 : t.focus();
      }
    );
  }
  async _create() {
    const t = this._newName.trim();
    if (!(!t || this._creating)) {
      this._creating = !0, this._createError = null;
      try {
        const e = await this._api.createView(t);
        this._views = [...this._views, e], this._createOpen = !1, this._editing = e;
      } catch (e) {
        this._createError = `Couldn't create the view: ${L(e)}`;
      } finally {
        this._creating = !1;
      }
    }
  }
  async _duplicate(t) {
    try {
      const e = await this._api.duplicateView(t.id);
      this._views = [...this._views, e], this._renderThumbs();
    } catch (e) {
      U(this, `Couldn't duplicate "${t.name}": ${L(e)}`);
    }
  }
  async _delete(t) {
    this._deleting = null;
    try {
      await this._api.deleteView(t.id), this._views = this._views.filter((e) => e.id !== t.id), U(this, `Deleted "${t.name}"`), this._refreshDevices();
    } catch (e) {
      U(this, `Couldn't delete "${t.name}": ${L(e)}`);
    }
  }
  _onSaved(t) {
    this._views = this._views.map((e) => e.id === t.id ? t : e), this._renderThumbs();
  }
  _devicesShowing(t) {
    return this._devices.filter((e) => e.assigned_views.includes(t));
  }
  // ---- render ------------------------------------------------------------------------------
  render() {
    var t, e, i, s;
    return this._editing && this._config ? c`<gm-view-editor
        .hass=${this.hass}
        .config=${this._config}
        .api=${this._api}
        .view=${this._editing}
        .devices=${this._devices}
        .initialDeviceId=${this._editingDeviceId}
        .previews=${{
      url: String(((e = (t = this.panel) == null ? void 0 : t.config) == null ? void 0 : e.previews_url) ?? "/geekmagic_previews"),
      version: String(((s = (i = this.panel) == null ? void 0 : i.config) == null ? void 0 : s.previews_hash) ?? "dev")
    }}
        @saved=${(r) => this._onSaved(r.detail)}
        @devices-changed=${() => this._refreshDevices()}
        @leave=${() => {
      this._editing = null, this._editingDeviceId = null;
    }}
      ></gm-view-editor>` : c`
      <div class="toolbar">
        <ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>
        <div class="title">GeekMagic</div>
      </div>
      <div class="content">${this._renderMain()}</div>
      ${this._config ? c`<ha-button class="fab" variant="brand" appearance="accent" size="l" @click=${this._openCreate}>
            <ha-svg-icon slot="start" .path=${z.plus}></ha-svg-icon>Add view
          </ha-button>` : u}
      ${this._renderCreateDialog()} ${this._renderDeleteDialog()}
    `;
  }
  _renderMain() {
    if (this._loadError)
      return c`<div class="page">
        <ha-alert alert-type="error" title="Couldn't load GeekMagic">
          ${this._loadError}
          <ha-button slot="action" appearance="plain" @click=${() => this._load()}>Retry</ha-button>
        </ha-alert>
      </div>`;
    if (!this._config)
      return c`<div class="loading"><ha-spinner></ha-spinner></div>`;
    const t = this._width < 700;
    return c`<div class="page ${t ? "narrow" : ""}">
      <section>
        <h2 class="section-title">
          ${this._devices.length === 1 ? "Display" : "Displays"}
          ${this._devices.length > 1 ? c`<span class="count">${this._devices.length}</span>` : u}
        </h2>
        ${this._devices.length ? c`<div class="devices">
              ${this._devices.map(
      (e) => c`<gm-device-card
                  .hass=${this.hass}
                  .api=${this._api}
                  .device=${e}
                  .views=${this._views}
                  .thumbs=${this._thumbs}
                  .narrow=${t}
                  @devices-changed=${() => this._refreshDevices()}
                  @edit-view=${(i) => {
        const s = this._views.find((r) => r.id === i.detail);
        s && (this._editing = s, this._editingDeviceId = null);
      }}
                  @customize-view=${(i) => {
        const s = this._views.find((r) => r.id === i.detail.viewId);
        s && (this._editing = s, this._editingDeviceId = i.detail.entryId);
      }}
                ></gm-device-card>`
    )}
            </div>` : c`<ha-alert alert-type="info" title="No displays yet">
              Add your GeekMagic display in
              <a href="/config/integrations/integration/geekmagic">Settings → Devices &amp; services</a>,
              then pick the views it shows here.
            </ha-alert>`}
      </section>
      <section>
        <h2 class="section-title">Views <span class="count">${this._views.length}</span></h2>
        ${this._views.length ? c`<div class="views">${this._views.map((e) => this._renderViewCard(e))}</div>` : c`<div class="empty">
              <ha-icon icon="mdi:view-dashboard-edit-outline"></ha-icon>
              <h3>Create your first view</h3>
              <p class="muted">A view is one screen: a layout, a theme, and the widgets in it.</p>
              <ha-button variant="brand" appearance="accent" @click=${this._openCreate}>Create a view</ha-button>
            </div>`}
      </section>
    </div>`;
  }
  _renderViewCard(t) {
    const e = this._thumbs.get(t.id), i = this._devicesShowing(t.id);
    return c`<ha-card outlined class="view-card" @click=${() => this._editing = t}>
      <button class="reset preview focus-ring" aria-label="Edit ${t.name}">
        ${e ? c`<img src=${e} alt="" />` : this._failedThumbs.has(t.id) ? c`<span class="thumb-failed"><ha-icon icon="mdi:image-broken-variant"></ha-icon></span>` : c`<span class="skeleton"></span>`}
      </button>
      <div class="view-info">
        <div class="grow">
          <h3 class="ellipsis">${t.name}</h3>
          <div class="meta ellipsis">${xi(this._config, t)}</div>
          <div class="meta ellipsis on ${i.length ? "assigned" : ""}">
            ${i.length ? c`<ha-icon icon="mdi:monitor"></ha-icon>${i.length === 1 ? i[0].name : V(i.length, "display")}` : "Not on any display"}
          </div>
        </div>
        <gm-menu
          label="${t.name} actions"
          @click=${(s) => s.stopPropagation()}
          .items=${[
      { key: "edit", label: "Edit", icon: "mdi:pencil" },
      { key: "duplicate", label: "Duplicate", icon: "mdi:content-copy" },
      { key: "delete", label: "Delete", icon: "mdi:delete", danger: !0 }
    ]}
          @action=${(s) => {
      s.detail === "edit" && (this._editing = t), s.detail === "duplicate" && this._duplicate(t), s.detail === "delete" && (this._deleting = t);
    }}
        ></gm-menu>
      </div>
    </ha-card>`;
  }
  _renderCreateDialog() {
    if (!this._createOpen) return u;
    const t = () => {
      this._creating || (this._createOpen = !1);
    };
    return c`<gm-dialog open heading="New view" @cancel=${t}>
      <ha-input
        class="create-view-name"
        label="Name"
        .value=${this._newName}
        @input=${(e) => this._newName = e.target.value}
        @keydown=${(e) => {
      e.key === "Enter" && this._create();
    }}
      ></ha-input>
      ${this._createError ? c`<ha-alert alert-type="error">${this._createError}</ha-alert>` : u}
      <ha-button slot="actions" appearance="plain" ?disabled=${this._creating} @click=${t}>Cancel</ha-button>
      <ha-button
        slot="actions"
        variant="brand"
        appearance="accent"
        ?disabled=${!this._newName.trim() || this._creating}
        .loading=${this._creating}
        @click=${() => this._create()}
        >Create</ha-button
      >
    </gm-dialog>`;
  }
  _renderDeleteDialog() {
    const t = this._deleting;
    if (!t) return u;
    const e = this._devicesShowing(t.id);
    return c`<gm-dialog open heading='Delete "${t.name}"?' @cancel=${() => this._deleting = null}>
      ${e.length ? c`It will be removed from the rotation of ${e.map((i) => i.name).join(", ")}. This can't be undone.` : "This can't be undone."}
      <ha-button slot="actions" appearance="plain" @click=${() => this._deleting = null}>Cancel</ha-button>
      <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._delete(t)}>Delete</ha-button>
    </gm-dialog>`;
  }
};
O.styles = [
  $e,
  B`
      :host {
        display: flex;
        flex-direction: column;
        /* HA gives custom panels no height: fill the viewport so the toolbar
           stays put and .content is the one scroller. */
        height: 100vh;
        height: 100dvh;
        background: var(--primary-background-color);
        color: var(--primary-text-color);
      }
      gm-view-editor {
        flex: 1;
        min-height: 0;
      }
      .toolbar {
        display: flex;
        align-items: center;
        gap: 4px;
        height: var(--header-height, 56px);
        padding: 0 12px 0 4px;
        flex: none;
        background: var(--app-header-background-color, var(--primary-background-color));
        color: var(--app-header-text-color, var(--primary-text-color));
        border-bottom: var(--app-header-border-bottom, 1px solid var(--divider-color));
      }
      .title {
        font-size: 20px;
        line-height: 28px;
        margin-left: 12px;
      }
      .content {
        flex: 1;
        overflow: auto;
      }
      .page {
        max-width: 1200px;
        margin: 0 auto;
        padding: 24px 24px 104px;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 32px;
      }
      .page.narrow {
        padding: 16px 16px 104px;
        gap: 24px;
      }
      .page.narrow .views {
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 12px;
      }
      .loading {
        display: flex;
        justify-content: center;
        padding: 96px 0;
      }
      .devices {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 16px;
      }
      section {
        min-width: 0;
      }
      .views {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
        gap: 16px;
      }
      .view-card {
        cursor: pointer;
        overflow: hidden;
        transition: box-shadow 0.15s;
      }
      .view-card:hover {
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.12);
      }
      .preview {
        display: block;
        width: 100%;
        aspect-ratio: 1;
        background: #000;
      }
      .preview img,
      .preview .skeleton,
      .thumb-failed {
        display: block;
        width: 100%;
        height: 100%;
      }
      .thumb-failed {
        display: flex;
        align-items: center;
        justify-content: center;
        color: rgba(255, 255, 255, 0.5);
        --mdc-icon-size: 40px;
      }
      .view-info {
        display: flex;
        align-items: flex-start;
        gap: 4px;
        padding: 12px 4px 12px 16px;
        border-top: 1px solid var(--divider-color);
      }
      .view-info h3 {
        font-size: 16px;
        font-weight: 500;
        line-height: 24px;
      }
      .meta {
        font-size: 13px;
        line-height: 18px;
        color: var(--secondary-text-color);
      }
      .on {
        display: flex;
        align-items: center;
        gap: 4px;
        margin-top: 2px;
        --mdc-icon-size: 14px;
      }
      .on.assigned {
        color: var(--primary-color);
      }
      .empty {
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 8px;
        padding: 48px 24px;
        text-align: center;
        border: 2px dashed var(--divider-color);
        border-radius: var(--gm-radius);
        --mdc-icon-size: 48px;
        color: var(--secondary-text-color);
      }
      .empty h3 {
        color: var(--primary-text-color);
        font-size: 18px;
        font-weight: 500;
      }
      .empty ha-button {
        margin-top: 8px;
      }
      .fab {
        position: fixed;
        right: 24px;
        bottom: 24px;
        z-index: 3;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
        border-radius: 999px;
        --ha-button-border-radius: 999px;
      }
      ha-alert a {
        color: var(--primary-color);
      }
      gm-dialog ha-input {
        display: block;
      }
      gm-dialog ha-alert {
        display: block;
        margin-top: 12px;
      }
    `
];
C([
  _({ attribute: !1 })
], O.prototype, "hass", 2);
C([
  _({ type: Boolean })
], O.prototype, "narrow", 2);
C([
  _({ attribute: !1 })
], O.prototype, "route", 2);
C([
  _({ attribute: !1 })
], O.prototype, "panel", 2);
C([
  m()
], O.prototype, "_config", 2);
C([
  m()
], O.prototype, "_views", 2);
C([
  m()
], O.prototype, "_devices", 2);
C([
  m()
], O.prototype, "_loadError", 2);
C([
  m()
], O.prototype, "_editing", 2);
C([
  m()
], O.prototype, "_editingDeviceId", 2);
C([
  m()
], O.prototype, "_thumbs", 2);
C([
  m()
], O.prototype, "_failedThumbs", 2);
C([
  m()
], O.prototype, "_createOpen", 2);
C([
  m()
], O.prototype, "_newName", 2);
C([
  m()
], O.prototype, "_creating", 2);
C([
  m()
], O.prototype, "_createError", 2);
C([
  m()
], O.prototype, "_deleting", 2);
C([
  m()
], O.prototype, "_width", 2);
O = C([
  J("geekmagic-panel")
], O);
export {
  O as GeekMagicPanel
};
