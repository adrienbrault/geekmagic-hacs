/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ke = globalThis, Ge = ke.ShadowRoot && (ke.ShadyCSS === void 0 || ke.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Ke = Symbol(), nt = /* @__PURE__ */ new WeakMap();
let zt = class {
  constructor(e, i, s) {
    if (this._$cssResult$ = !0, s !== Ke) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = i;
  }
  get styleSheet() {
    let e = this.o;
    const i = this.t;
    if (Ge && e === void 0) {
      const s = i !== void 0 && i.length === 1;
      s && (e = nt.get(i)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), s && nt.set(i, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Ft = (t) => new zt(typeof t == "string" ? t : t + "", void 0, Ke), J = (t, ...e) => {
  const i = t.length === 1 ? t[0] : e.reduce((s, r, n) => s + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(r) + t[n + 1], t[0]);
  return new zt(i, t, Ke);
}, Gt = (t, e) => {
  if (Ge) t.adoptedStyleSheets = e.map((i) => i instanceof CSSStyleSheet ? i : i.styleSheet);
  else for (const i of e) {
    const s = document.createElement("style"), r = ke.litNonce;
    r !== void 0 && s.setAttribute("nonce", r), s.textContent = i.cssText, t.appendChild(s);
  }
}, at = Ge ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let i = "";
  for (const s of e.cssRules) i += s.cssText;
  return Ft(i);
})(t) : t;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const { is: Kt, defineProperty: Jt, getOwnPropertyDescriptor: Zt, getOwnPropertyNames: Yt, getOwnPropertySymbols: Xt, getPrototypeOf: Qt } = Object, K = globalThis, ot = K.trustedTypes, ei = ot ? ot.emptyScript : "", Pe = K.reactiveElementPolyfillSupport, ue = (t, e) => t, Se = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? ei : null;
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
} }, Je = (t, e) => !Kt(t, e), lt = { attribute: !0, type: String, converter: Se, reflect: !1, useDefault: !1, hasChanged: Je };
Symbol.metadata ?? (Symbol.metadata = Symbol("metadata")), K.litPropertyMetadata ?? (K.litPropertyMetadata = /* @__PURE__ */ new WeakMap());
let ae = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ?? (this.l = [])).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, i = lt) {
    if (i.state && (i.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((i = Object.create(i)).wrapped = !0), this.elementProperties.set(e, i), !i.noAccessor) {
      const s = Symbol(), r = this.getPropertyDescriptor(e, s, i);
      r !== void 0 && Jt(this.prototype, e, r);
    }
  }
  static getPropertyDescriptor(e, i, s) {
    const { get: r, set: n } = Zt(this.prototype, e) ?? { get() {
      return this[i];
    }, set(a) {
      this[i] = a;
    } };
    return { get: r, set(a) {
      const o = r == null ? void 0 : r.call(this);
      n == null || n.call(this, a), this.requestUpdate(e, o, s);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? lt;
  }
  static _$Ei() {
    if (this.hasOwnProperty(ue("elementProperties"))) return;
    const e = Qt(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(ue("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(ue("properties"))) {
      const i = this.properties, s = [...Yt(i), ...Xt(i)];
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
      for (const r of s) i.unshift(at(r));
    } else e !== void 0 && i.push(at(e));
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
    return Gt(e, this.constructor.elementStyles), e;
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
      const a = (((n = s.converter) == null ? void 0 : n.toAttribute) !== void 0 ? s.converter : Se).toAttribute(i, s.type);
      this._$Em = e, a == null ? this.removeAttribute(r) : this.setAttribute(r, a), this._$Em = null;
    }
  }
  _$AK(e, i) {
    var n, a;
    const s = this.constructor, r = s._$Eh.get(e);
    if (r !== void 0 && this._$Em !== r) {
      const o = s.getPropertyOptions(r), c = typeof o.converter == "function" ? { fromAttribute: o.converter } : ((n = o.converter) == null ? void 0 : n.fromAttribute) !== void 0 ? o.converter : Se;
      this._$Em = r;
      const h = c.fromAttribute(i, o.type);
      this[r] = h ?? ((a = this._$Ej) == null ? void 0 : a.get(r)) ?? h, this._$Em = null;
    }
  }
  requestUpdate(e, i, s) {
    var r;
    if (e !== void 0) {
      const n = this.constructor, a = this[e];
      if (s ?? (s = n.getPropertyOptions(e)), !((s.hasChanged ?? Je)(a, i) || s.useDefault && s.reflect && a === ((r = this._$Ej) == null ? void 0 : r.get(e)) && !this.hasAttribute(n._$Eu(e, s)))) return;
      this.C(e, i, s);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, i, { useDefault: s, reflect: r, wrapped: n }, a) {
    s && !(this._$Ej ?? (this._$Ej = /* @__PURE__ */ new Map())).has(e) && (this._$Ej.set(e, a ?? i ?? this[e]), n !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || s || (i = void 0), this._$AL.set(e, i)), r === !0 && this._$Em !== e && (this._$Eq ?? (this._$Eq = /* @__PURE__ */ new Set())).add(e));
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
        for (const [n, a] of this._$Ep) this[n] = a;
        this._$Ep = void 0;
      }
      const r = this.constructor.elementProperties;
      if (r.size > 0) for (const [n, a] of r) {
        const { wrapped: o } = a, c = this[n];
        o !== !0 || this._$AL.has(n) || c === void 0 || this.C(n, void 0, a, c);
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
ae.elementStyles = [], ae.shadowRootOptions = { mode: "open" }, ae[ue("elementProperties")] = /* @__PURE__ */ new Map(), ae[ue("finalized")] = /* @__PURE__ */ new Map(), Pe == null || Pe({ ReactiveElement: ae }), (K.reactiveElementVersions ?? (K.reactiveElementVersions = [])).push("2.1.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ge = globalThis, Ae = ge.trustedTypes, ct = Ae ? Ae.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, Ct = "$lit$", G = `lit$${Math.random().toFixed(9).slice(2)}$`, Et = "?" + G, ti = `<${Et}>`, te = document, ve = () => te.createComment(""), me = (t) => t === null || typeof t != "object" && typeof t != "function", Ze = Array.isArray, ii = (t) => Ze(t) || typeof (t == null ? void 0 : t[Symbol.iterator]) == "function", Te = `[ 	
\f\r]`, pe = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, ht = /-->/g, dt = />/g, Y = RegExp(`>|${Te}(?:([^\\s"'>=/]+)(${Te}*=${Te}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), pt = /'/g, ut = /"/g, Ot = /^(?:script|style|textarea|title)$/i, Pt = (t) => (e, ...i) => ({ _$litType$: t, strings: e, values: i }), l = Pt(1), si = Pt(2), le = Symbol.for("lit-noChange"), g = Symbol.for("lit-nothing"), gt = /* @__PURE__ */ new WeakMap(), X = te.createTreeWalker(te, 129);
function Tt(t, e) {
  if (!Ze(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ct !== void 0 ? ct.createHTML(e) : e;
}
const ri = (t, e) => {
  const i = t.length - 1, s = [];
  let r, n = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = pe;
  for (let o = 0; o < i; o++) {
    const c = t[o];
    let h, p, d = -1, u = 0;
    for (; u < c.length && (a.lastIndex = u, p = a.exec(c), p !== null); ) u = a.lastIndex, a === pe ? p[1] === "!--" ? a = ht : p[1] !== void 0 ? a = dt : p[2] !== void 0 ? (Ot.test(p[2]) && (r = RegExp("</" + p[2], "g")), a = Y) : p[3] !== void 0 && (a = Y) : a === Y ? p[0] === ">" ? (a = r ?? pe, d = -1) : p[1] === void 0 ? d = -2 : (d = a.lastIndex - p[2].length, h = p[1], a = p[3] === void 0 ? Y : p[3] === '"' ? ut : pt) : a === ut || a === pt ? a = Y : a === ht || a === dt ? a = pe : (a = Y, r = void 0);
    const m = a === Y && t[o + 1].startsWith("/>") ? " " : "";
    n += a === pe ? c + ti : d >= 0 ? (s.push(h), c.slice(0, d) + Ct + c.slice(d) + G + m) : c + G + (d === -2 ? o : m);
  }
  return [Tt(t, n + (t[i] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), s];
};
class _e {
  constructor({ strings: e, _$litType$: i }, s) {
    let r;
    this.parts = [];
    let n = 0, a = 0;
    const o = e.length - 1, c = this.parts, [h, p] = ri(e, i);
    if (this.el = _e.createElement(h, s), X.currentNode = this.el.content, i === 2 || i === 3) {
      const d = this.el.content.firstChild;
      d.replaceWith(...d.childNodes);
    }
    for (; (r = X.nextNode()) !== null && c.length < o; ) {
      if (r.nodeType === 1) {
        if (r.hasAttributes()) for (const d of r.getAttributeNames()) if (d.endsWith(Ct)) {
          const u = p[a++], m = r.getAttribute(d).split(G), _ = /([.?@])?(.*)/.exec(u);
          c.push({ type: 1, index: n, name: _[2], strings: m, ctor: _[1] === "." ? ai : _[1] === "?" ? oi : _[1] === "@" ? li : De }), r.removeAttribute(d);
        } else d.startsWith(G) && (c.push({ type: 6, index: n }), r.removeAttribute(d));
        if (Ot.test(r.tagName)) {
          const d = r.textContent.split(G), u = d.length - 1;
          if (u > 0) {
            r.textContent = Ae ? Ae.emptyScript : "";
            for (let m = 0; m < u; m++) r.append(d[m], ve()), X.nextNode(), c.push({ type: 2, index: ++n });
            r.append(d[u], ve());
          }
        }
      } else if (r.nodeType === 8) if (r.data === Et) c.push({ type: 2, index: n });
      else {
        let d = -1;
        for (; (d = r.data.indexOf(G, d + 1)) !== -1; ) c.push({ type: 7, index: n }), d += G.length - 1;
      }
      n++;
    }
  }
  static createElement(e, i) {
    const s = te.createElement("template");
    return s.innerHTML = e, s;
  }
}
function ce(t, e, i = t, s) {
  var a, o;
  if (e === le) return e;
  let r = s !== void 0 ? (a = i._$Co) == null ? void 0 : a[s] : i._$Cl;
  const n = me(e) ? void 0 : e._$litDirective$;
  return (r == null ? void 0 : r.constructor) !== n && ((o = r == null ? void 0 : r._$AO) == null || o.call(r, !1), n === void 0 ? r = void 0 : (r = new n(t), r._$AT(t, i, s)), s !== void 0 ? (i._$Co ?? (i._$Co = []))[s] = r : i._$Cl = r), r !== void 0 && (e = ce(t, r._$AS(t, e.values), r, s)), e;
}
class ni {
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
    let n = X.nextNode(), a = 0, o = 0, c = s[0];
    for (; c !== void 0; ) {
      if (a === c.index) {
        let h;
        c.type === 2 ? h = new be(n, n.nextSibling, this, e) : c.type === 1 ? h = new c.ctor(n, c.name, c.strings, this, e) : c.type === 6 && (h = new ci(n, this, e)), this._$AV.push(h), c = s[++o];
      }
      a !== (c == null ? void 0 : c.index) && (n = X.nextNode(), a++);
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
    this.type = 2, this._$AH = g, this._$AN = void 0, this._$AA = e, this._$AB = i, this._$AM = s, this.options = r, this._$Cv = (r == null ? void 0 : r.isConnected) ?? !0;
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
    e = ce(this, e, i), me(e) ? e === g || e == null || e === "" ? (this._$AH !== g && this._$AR(), this._$AH = g) : e !== this._$AH && e !== le && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ii(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== g && me(this._$AH) ? this._$AA.nextSibling.data = e : this.T(te.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    var n;
    const { values: i, _$litType$: s } = e, r = typeof s == "number" ? this._$AC(e) : (s.el === void 0 && (s.el = _e.createElement(Tt(s.h, s.h[0]), this.options)), s);
    if (((n = this._$AH) == null ? void 0 : n._$AD) === r) this._$AH.p(i);
    else {
      const a = new ni(r, this), o = a.u(this.options);
      a.p(i), this.T(o), this._$AH = a;
    }
  }
  _$AC(e) {
    let i = gt.get(e.strings);
    return i === void 0 && gt.set(e.strings, i = new _e(e)), i;
  }
  k(e) {
    Ze(this._$AH) || (this._$AH = [], this._$AR());
    const i = this._$AH;
    let s, r = 0;
    for (const n of e) r === i.length ? i.push(s = new be(this.O(ve()), this.O(ve()), this, this.options)) : s = i[r], s._$AI(n), r++;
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
class De {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, i, s, r, n) {
    this.type = 1, this._$AH = g, this._$AN = void 0, this.element = e, this.name = i, this._$AM = r, this.options = n, s.length > 2 || s[0] !== "" || s[1] !== "" ? (this._$AH = Array(s.length - 1).fill(new String()), this.strings = s) : this._$AH = g;
  }
  _$AI(e, i = this, s, r) {
    const n = this.strings;
    let a = !1;
    if (n === void 0) e = ce(this, e, i, 0), a = !me(e) || e !== this._$AH && e !== le, a && (this._$AH = e);
    else {
      const o = e;
      let c, h;
      for (e = n[0], c = 0; c < n.length - 1; c++) h = ce(this, o[s + c], i, c), h === le && (h = this._$AH[c]), a || (a = !me(h) || h !== this._$AH[c]), h === g ? e = g : e !== g && (e += (h ?? "") + n[c + 1]), this._$AH[c] = h;
    }
    a && !r && this.j(e);
  }
  j(e) {
    e === g ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class ai extends De {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === g ? void 0 : e;
  }
}
class oi extends De {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== g);
  }
}
class li extends De {
  constructor(e, i, s, r, n) {
    super(e, i, s, r, n), this.type = 5;
  }
  _$AI(e, i = this) {
    if ((e = ce(this, e, i, 0) ?? g) === le) return;
    const s = this._$AH, r = e === g && s !== g || e.capture !== s.capture || e.once !== s.once || e.passive !== s.passive, n = e !== g && (s === g || r);
    r && this.element.removeEventListener(this.name, this, s), n && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    var i;
    typeof this._$AH == "function" ? this._$AH.call(((i = this.options) == null ? void 0 : i.host) ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class ci {
  constructor(e, i, s) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = i, this.options = s;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    ce(this, e);
  }
}
const Le = ge.litHtmlPolyfillSupport;
Le == null || Le(_e, be), (ge.litHtmlVersions ?? (ge.litHtmlVersions = [])).push("3.3.1");
const hi = (t, e, i) => {
  const s = (i == null ? void 0 : i.renderBefore) ?? e;
  let r = s._$litPart$;
  if (r === void 0) {
    const n = (i == null ? void 0 : i.renderBefore) ?? null;
    s._$litPart$ = r = new be(e.insertBefore(ve(), n), n, void 0, i ?? {});
  }
  return r._$AI(t), r;
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ee = globalThis;
class V extends ae {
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
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = hi(i, this.renderRoot, this.renderOptions);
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
    return le;
  }
}
var Mt;
V._$litElement$ = !0, V.finalized = !0, (Mt = ee.litElementHydrateSupport) == null || Mt.call(ee, { LitElement: V });
const He = ee.litElementPolyfillSupport;
He == null || He({ LitElement: V });
(ee.litElementVersions ?? (ee.litElementVersions = [])).push("4.2.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const re = (t) => (e, i) => {
  i !== void 0 ? i.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const di = { attribute: !0, type: String, converter: Se, reflect: !1, hasChanged: Je }, pi = (t = di, e, i) => {
  const { kind: s, metadata: r } = i;
  let n = globalThis.litPropertyMetadata.get(r);
  if (n === void 0 && globalThis.litPropertyMetadata.set(r, n = /* @__PURE__ */ new Map()), s === "setter" && ((t = Object.create(t)).wrapped = !0), n.set(i.name, t), s === "accessor") {
    const { name: a } = i;
    return { set(o) {
      const c = e.get.call(this);
      e.set.call(this, o), this.requestUpdate(a, c, t);
    }, init(o) {
      return o !== void 0 && this.C(a, void 0, t, o), o;
    } };
  }
  if (s === "setter") {
    const { name: a } = i;
    return function(o) {
      const c = this[a];
      e.call(this, o), this.requestUpdate(a, c, t);
    };
  }
  throw Error("Unsupported decorator location: " + s);
};
function x(t) {
  return (e, i) => typeof i == "object" ? pi(t, e, i) : ((s, r, n) => {
    const a = r.hasOwnProperty(n);
    return r.constructor.createProperty(n, s), a ? Object.getOwnPropertyDescriptor(r, n) : void 0;
  })(t, e, i);
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function f(t) {
  return x({ ...t, state: !0, attribute: !1 });
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ui = (t, e, i) => (i.configurable = !0, i.enumerable = !0, Reflect.decorate && typeof e != "object" && Object.defineProperty(t, e, i), i);
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function gi(t, e) {
  return (i, s, r) => {
    const n = (a) => {
      var o;
      return ((o = a.renderRoot) == null ? void 0 : o.querySelector(t)) ?? null;
    };
    return ui(i, s, { get() {
      return n(this);
    } });
  };
}
class vi {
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
    overrides: n,
    width: a,
    height: o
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
      ...n && Object.keys(n).length ? { overrides: n } : {},
      ...a ? { width: a } : {},
      ...o ? { height: o } : {}
    });
  }
  callService(e, i, s) {
    return this.hass().callService(e, i, s);
  }
}
async function We(t, e, i) {
  const s = [...t], r = Array.from({ length: Math.min(e, s.length) }, async () => {
    for (; s.length; ) await i(s.shift());
  });
  await Promise.all(r);
}
const qe = (t) => `data:image/png;base64,${t}`, vt = (t) => `data:${t.content_type};base64,${t.image}`;
class mi {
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
      this.set({ loading: !1, error: U(s) });
    }
  }
}
function U(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
function we(t) {
  return JSON.parse(JSON.stringify(t));
}
function Q(t, e) {
  return t.widgets.find((i) => i.slot === e);
}
function Be(t, e, i) {
  const r = Q(t, e) ? t.widgets.map((n) => n.slot === e ? { ...n, ...i, slot: e } : n) : [...t.widgets, { type: "", ...i, slot: e }];
  return { ...t, widgets: r };
}
function _i(t, e, i, s = {}) {
  const r = Q(t, e), n = { slot: e, type: i, options: { ...s } };
  r != null && r.entity_id && (n.entity_id = r.entity_id), r != null && r.label && (n.label = r.label);
  const a = r ? t.widgets.map((o) => o.slot === e ? n : o) : [...t.widgets, n];
  return { ...t, widgets: a };
}
function fi(t, e, i, s) {
  const r = Q(t, e), n = { ...(r == null ? void 0 : r.options) ?? {} };
  return s === void 0 ? delete n[i] : n[i] = s, Be(t, e, { options: n });
}
function mt(t, e, i) {
  if (e === i) return t;
  const s = t.widgets.map(
    (r) => r.slot === e ? { ...r, slot: i } : r.slot === i ? { ...r, slot: e } : r
  );
  return { ...t, widgets: s };
}
function bi(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot !== e) };
}
function yi(t, e) {
  return t.widgets.filter((i) => i.slot >= e && i.type);
}
function $i(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot < e) };
}
function xi(t, e) {
  return t.widgets.filter((i) => i.type && i.slot < e).length;
}
function q(t, e, i = `${e}s`) {
  return `${t} ${t === 1 ? e : i}`;
}
function _t(t) {
  return `${Math.ceil(t / 1024)} KB`;
}
function Fe(t, e) {
  var i;
  return ((i = t == null ? void 0 : t.layout_types[e]) == null ? void 0 : i.slots) ?? 4;
}
function wi(t, e) {
  var a, o;
  const i = e.layout === "custom" ? "Custom" : ((a = t == null ? void 0 : t.layout_types[e.layout]) == null ? void 0 : a.name) ?? e.layout, s = (t == null ? void 0 : t.themes[e.theme]) ?? e.theme, r = e.layout === "custom" && ((o = e.custom_slots) != null && o.length) ? e.custom_slots.length : Fe(t, e.layout), n = xi(e, r);
  return `${i} · ${s} · ${q(n, "widget")}`;
}
function ki(t, e, i) {
  return t.label ? t.label : t.entity_id ? e(t.entity_id) ?? t.entity_id : i;
}
function Si(t) {
  const e = [5, 10, 15, 30, 60, 120, 300];
  return (e.includes(t) || t <= 0 ? e : [...e, t].sort((s, r) => s - r)).map((s) => ({ value: s, label: Lt(s) }));
}
function Lt(t) {
  return t < 60 ? `${t} s` : t % 60 === 0 ? `${t / 60} min` : `${Math.floor(t / 60)} min ${t % 60} s`;
}
function Ai(t, e) {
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
const Me = J`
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
`, ft = {
  values: "#0a84ff",
  home: "#30a14e",
  time: "#ff9f0a",
  history: "#8e5cf6",
  pictures: "#e0436b",
  custom: "#5f6b7a"
}, Mi = {
  values: "Values",
  home: "Home",
  time: "Time & weather",
  history: "History",
  pictures: "Pictures",
  custom: "Custom"
}, O = {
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
function zi(t, e = 1500) {
  const s = 6e4 - t % 6e4 + e;
  return s > 6e4 ? s - 6e4 : s;
}
function Ht(t, e = 1500) {
  let i;
  const s = () => {
    i = setTimeout(() => {
      s(), t();
    }, zi(Date.now(), e));
  };
  return s(), () => clearTimeout(i);
}
const bt = "Settings → Devices & services";
function Nt(t) {
  const e = t.state ?? "loaded";
  return e === "loaded" ? t.online ? { kind: "online", live: !0, label: "Online" } : { kind: "offline", live: !0, label: "Offline" } : t.disabled ? {
    kind: "disabled",
    live: !1,
    label: "Disabled",
    title: "This display is disabled",
    hint: `Enable it in ${bt} to show your views on it again.`,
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
    hint: `Check the Home Assistant logs, then reload it from ${bt}.`,
    alert: "error"
  };
}
function Ci(t) {
  return t.some((e) => {
    const i = Nt(e).kind;
    return i === "retrying" || i === "starting";
  });
}
function fe(t, e, i) {
  const s = e + i;
  if (e < 0 || e >= t.length || s < 0 || s >= t.length)
    return t;
  const r = [...t], [n] = r.splice(e, 1);
  return r.splice(s, 0, n), r;
}
function Ei(t, e, i) {
  return fe(t, e, i - e);
}
function Oi(t, e) {
  return [...t, ...e.filter((i) => !t.includes(i))];
}
function Pi(t, e) {
  return t.filter((i) => i !== e);
}
function Rt(t, e = []) {
  return t.filter((i) => !e.includes(i));
}
function yt(t, e, i, s = []) {
  const r = Rt(t, s), n = e ? t.indexOf(e) : -1;
  if (n < 0) {
    const a = r.length ? r : t;
    return a.length ? a[i === 1 ? 0 : a.length - 1] : null;
  }
  for (let a = 1; a < t.length; a++) {
    const o = t[(n + i * a + t.length * a) % t.length];
    if (!s.includes(o)) return o;
  }
  return e;
}
function Ye(t, e) {
  if (t.value !== void 0 && t.value !== null)
    return t.value;
  if (t.index !== void 0 && t.index !== null)
    return e[t.index];
}
var Ti = Object.defineProperty, Li = Object.getOwnPropertyDescriptor, ze = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Li(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && Ti(e, i, r), r;
};
let he = class extends V {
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
    return l`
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
he.styles = J`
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
  x()
], he.prototype, "heading", 2);
ze([
  x({ type: Boolean, reflect: !0 })
], he.prototype, "open", 2);
ze([
  gi("dialog")
], he.prototype, "_dialog", 2);
he = ze([
  re("gm-dialog")
], he);
const Hi = 8;
function Ni(t, e, i, s = Hi) {
  const r = Math.max(s, i.width - t.right), n = Math.max(0, i.height - t.bottom - s), a = Math.max(0, t.top - s);
  return e <= n || n >= a ? { top: t.bottom, right: r, maxHeight: n } : { bottom: i.height - t.top, right: r, maxHeight: a };
}
var Ri = Object.defineProperty, ji = Object.getOwnPropertyDescriptor, ye = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? ji(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && Ri(e, i, r), r;
};
let ie = class extends V {
  constructor() {
    super(...arguments), this.items = [], this.label = "More actions", this._open = !1, this._at = { top: 0, right: 0, maxHeight: 0 }, this._outside = (t) => {
      t.composedPath().includes(this) || (this._open = !1);
    }, this._keys = (t) => {
      t.key === "Escape" && (this._open = !1);
    }, this._close = () => {
      this._open = !1;
    }, this._scrollAway = (t) => {
      this._open && !t.composedPath().some((e) => e instanceof HTMLElement && e.classList.contains("menu")) && (this._open = !1);
    };
  }
  connectedCallback() {
    super.connectedCallback(), document.addEventListener("click", this._outside, !0), document.addEventListener("keydown", this._keys), window.addEventListener("resize", this._close), document.addEventListener("wheel", this._scrollAway, { passive: !0, capture: !0 }), document.addEventListener("touchmove", this._scrollAway, { passive: !0, capture: !0 });
  }
  disconnectedCallback() {
    document.removeEventListener("click", this._outside, !0), document.removeEventListener("keydown", this._keys), window.removeEventListener("resize", this._close), document.removeEventListener("wheel", this._scrollAway, !0), document.removeEventListener("touchmove", this._scrollAway, !0), super.disconnectedCallback();
  }
  updated(t) {
    var e;
    if (t.has("_open") && this._open) {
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
    return l`
      <ha-icon-button
        .path=${O.dots}
        .label=${this.label}
        aria-haspopup="menu"
        aria-expanded=${this._open ? "true" : "false"}
        @click=${this._toggle}
      ></ha-icon-button>
      ${this._open ? l`<div
            class="menu"
            role="menu"
            style=${this._menuStyle()}
            @click=${(t) => t.stopPropagation()}
          >
            ${this.items.map(
      (t) => l`<button
                role="menuitem"
                class=${t.danger ? "danger" : ""}
                ?disabled=${t.disabled}
                @click=${(e) => this._pick(e, t)}
              >
                ${t.icon ? l`<ha-icon .icon=${t.icon}></ha-icon>` : g}
                <span>${t.label}</span>
              </button>`
    )}
          </div>` : g}
    `;
  }
};
ie.styles = J`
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
ye([
  x({ attribute: !1 })
], ie.prototype, "items", 2);
ye([
  x()
], ie.prototype, "label", 2);
ye([
  f()
], ie.prototype, "_open", 2);
ye([
  f()
], ie.prototype, "_at", 2);
ie = ye([
  re("gm-menu")
], ie);
var Ii = Object.defineProperty, Ui = Object.getOwnPropertyDescriptor, B = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ui(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && Ii(e, i, r), r;
};
let W = class extends V {
  constructor() {
    super(...arguments), this.src = null, this.alt = "", this.size = 240, this.width = 240, this.height = 240, this.imgClass = "", this.busy = !1, this.dim = !1;
  }
  render() {
    const t = this.width > 0 ? this.width : 240, e = this.height > 0 ? this.height : 240, i = Math.max(t, e), s = Math.round(this.size * t / i), r = Math.round(this.size * e / i), n = s >= t * 2 && r >= e * 2;
    return l`
      <div class="bezel" style="--size: ${this.size}px; --w: ${s}px; --h: ${r}px">
        <div class="screen">
          ${this.src ? l`<img
                class=${this.imgClass}
                src=${this.src}
                alt=${this.alt}
                draggable="false"
                style=${n ? "image-rendering: pixelated" : ""}
              />` : l`<div class="empty"><slot name="empty"></slot></div>`}
          <div class="overlay"><slot></slot></div>
          ${this.busy ? l`<div class="progress"></div>` : g}
        </div>
      </div>
    `;
  }
};
W.styles = J`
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
      width: var(--w, var(--size));
      height: var(--h, var(--size));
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
B([
  x()
], W.prototype, "src", 2);
B([
  x()
], W.prototype, "alt", 2);
B([
  x({ type: Number })
], W.prototype, "size", 2);
B([
  x({ type: Number })
], W.prototype, "width", 2);
B([
  x({ type: Number })
], W.prototype, "height", 2);
B([
  x({ attribute: "img-class" })
], W.prototype, "imgClass", 2);
B([
  x({ type: Boolean, reflect: !0 })
], W.prototype, "busy", 2);
B([
  x({ type: Boolean, reflect: !0 })
], W.prototype, "dim", 2);
W = B([
  re("gm-screen")
], W);
var Vi = Object.defineProperty, Wi = Object.getOwnPropertyDescriptor, N = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Wi(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && Vi(e, i, r), r;
};
let T = class extends V {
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
  _notify(t) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message: t }, bubbles: !0, composed: !0 })
    );
  }
  _changed() {
    this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: !0, composed: !0 }));
  }
  async _service(t, e, i, s) {
    try {
      await this.api.callService(t, e, i);
    } catch (r) {
      this._notify(`Couldn't ${s}: ${U(r)}`);
    }
    this._changed();
  }
  // ---- actions -------------------------------------------------------------------
  async _show(t) {
    if (t) {
      try {
        await this.api.showView(this.device.entry_id, t);
      } catch (e) {
        this._notify(`Couldn't show that view: ${U(e)}`);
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
      this._rotation = i, this._notify(`Couldn't ${e}: ${U(s)}`);
    }
    this._changed();
  }
  async _setCycling(t, e) {
    const i = this._skipped;
    this._skipped = e ? i.filter((s) => s !== t) : [...i, t];
    try {
      this._skipped = (await this.api.setViewCycling(this.device.entry_id, t, e)).skipped_views;
    } catch (s) {
      this._skipped = i, this._notify(`Couldn't ${e ? "include" : "skip"} the view: ${U(s)}`);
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
        this._setRotation(fe(this._rotation, e, -1), "reorder the rotation");
        break;
      case "later":
        this._setRotation(fe(this._rotation, e, 1), "reorder the rotation");
        break;
      case "remove":
        this._setRotation(Pi(this._rotation, t), "remove the view");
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
    const t = this.device, e = Nt(t), i = this._state("preview"), s = this._state("active"), r = (s == null ? void 0 : s.state) === "off", n = t.display_mode === "builtin", a = i && i.state !== "unavailable" ? Ai(i.attributes.entity_picture, i.state) : null, o = a && this.hass.hassUrl ? this.hass.hassUrl(a) : a, c = this.views.find((h) => h.id === t.current_view_id);
    return l`
      <ha-card outlined>
        <div class="top ${this.narrow ? "narrow" : ""}">
          <gm-screen
            .src=${o}
            .size=${this.narrow ? 200 : 184}
            .width=${t.width ?? 240}
            .height=${t.height ?? 240}
            alt="${t.name}'s screen"
            ?dim=${!t.online || r}
          >
            <div slot="empty" class="screen-empty">
              ${t.online ? l`<ha-spinner size="s"></ha-spinner><span>Waiting for the first frame</span>` : l`<ha-icon icon=${e.kind === "disabled" ? "mdi:monitor-off" : "mdi:lan-disconnect"}></ha-icon
                    ><span>${e.label}</span>`}
            </div>
            ${r ? l`<div class="screen-badge"><ha-icon icon="mdi:pause"></ha-icon></div>` : g}
          </gm-screen>
          <div class="info">
            <div class="name-row">
              <h2 class="ellipsis">${t.name}</h2>
              <span class="status ${e.kind}">
                <span class="led"></span>${e.label}
              </span>
              ${t.device_id ? l`<a
                    class="device-link focus-ring"
                    href="/config/devices/device/${t.device_id}"
                    title="Device info &amp; entities"
                    aria-label="Open ${t.name} device page"
                  >
                    <ha-icon icon="mdi:cog-outline"></ha-icon>
                    <span>Device</span>
                  </a>` : g}
            </div>
            <a class="host" href="http://${t.host}" target="_blank" rel="noopener noreferrer">${t.host}</a>

            ${e.live ? t.online ? r ? l`<div class="now">
                    <span class="now-label">Paused</span>
                    <ha-button size="s" appearance="filled" @click=${() => this._service("switch", "turn_on", { entity_id: s.entity_id }, "resume")}>Resume</ha-button>
                  </div>` : n ? l`<div class="now">
                      <ha-icon icon="mdi:television-classic"></ha-icon>
                      <span class="now-label">Built-in: <strong>${t.builtin_mode ?? "firmware screen"}</strong></span>
                      ${this._rotation.length ? l`<ha-button size="s" appearance="filled" @click=${() => this._show(Rt(this._rotation, this._skipped)[0] ?? this._rotation[0])}>Show my views</ha-button>` : g}
                    </div>` : l`<div class="now">
                      <span class="now-label">Now showing</span>
                      <strong class="ellipsis now-view">${(c == null ? void 0 : c.name) ?? (this._rotation.length ? "—" : "Welcome screen")}</strong>
                      ${this._rotation.length > 1 ? l`<span class="stepper">
                            <ha-icon-button .path=${O.prev} label="Previous view" @click=${() => this._show(yt(this._rotation, t.current_view_id ?? null, -1, this._skipped))}></ha-icon-button>
                            <ha-icon-button .path=${O.next} label="Next view" @click=${() => this._show(yt(this._rotation, t.current_view_id ?? null, 1, this._skipped))}></ha-icon-button>
                          </span>` : g}
                    </div>` : l`<ha-alert alert-type="warning">Can't reach the display at ${t.host}.</ha-alert>` : this._renderNotLoaded(e)}
            ${e.live ? this._renderControls(!t.online) : g}
          </div>
        </div>
        ${this._renderRotation(e.live)}
      </ha-card>
      ${this._addOpen ? this._renderAddDialog() : g}
    `;
  }
  _renderNotLoaded(t) {
    const e = this.device.reason;
    return l`<ha-alert class="not-loaded" alert-type=${t.alert ?? "warning"} title=${t.title ?? ""}>
      ${e ? l`<div class="reason">${e}</div>` : g}
      ${t.hint ? l`<div>${t.hint}</div>` : g}
    </ha-alert>`;
  }
  _renderControls(t) {
    const e = this._state("brightness"), i = this._state("view_cycling"), s = this._state("cycle_interval"), r = this._brightness ?? Number((e == null ? void 0 : e.state) ?? NaN), n = Number((s == null ? void 0 : s.state) ?? NaN), a = Si(Number.isFinite(n) ? n : 30);
    return l`<div class="controls">
      ${e && Number.isFinite(r) ? l`<div class="control">
            <ha-icon icon="mdi:brightness-6" title="Brightness"></ha-icon>
            <ha-slider
              class="grow"
              min="0"
              max="100"
              step="1"
              .value=${r}
              ?disabled=${t}
              aria-label="Brightness"
              @input=${(o) => this._brightness = Number(o.target.value)}
              @change=${async (o) => {
      const c = Number(o.target.value);
      await this._service("number", "set_value", { entity_id: e.entity_id, value: c }, "set the brightness"), this._brightness = null;
    }}
            ></ha-slider>
            <span class="value">${Math.round(r)}%</span>
          </div>` : g}
      ${i && this._rotation.length > 1 ? l`<div class="control">
            <ha-icon icon="mdi:rotate-right" title="Rotate views"></ha-icon>
            <label class="grow switch-label" for="cycle-${this.device.entry_id}">Rotate views</label>
            ${i.state === "on" && s && Number.isFinite(n) ? l`<ha-select
                  class="interval"
                  label="Every"
                  .value=${String(n)}
                  .options=${a.map((o) => ({ value: String(o.value), label: o.label }))}
                  ?disabled=${t}
                  @selected=${(o) => {
      const c = Ye(o.detail, a.map((h) => String(h.value)));
      c && Number(c) !== n && this._service("number", "set_value", { entity_id: s.entity_id, value: Number(c) }, "change the interval");
    }}
                  @closed=${(o) => o.stopPropagation()}
                >
                  ${a.map((o) => l`<mwc-list-item value=${String(o.value)}>${o.label}</mwc-list-item>`)}
                </ha-select>` : g}
            <ha-switch
              id="cycle-${this.device.entry_id}"
              .checked=${i.state === "on"}
              ?disabled=${t}
              @change=${(o) => this._service("switch", o.target.checked ? "turn_on" : "turn_off", { entity_id: i.entity_id }, "change rotation")}
            ></ha-switch>
          </div>` : g}
    </div>`;
  }
  /** ``live``: the display runs, so a view can be shown now. */
  _renderRotation(t) {
    var o, c;
    const e = new Map(this.views.map((h) => [h.id, h])), i = this._rotation.filter((h) => e.has(h)), s = ((o = this._state("view_cycling")) == null ? void 0 : o.state) === "on", r = this.views.filter((h) => !this._rotation.includes(h.id)), n = this.device.display_mode === "builtin" ? null : this.device.current_view_id, a = i.filter((h) => this._skipped.includes(h)).length;
    return l`<div class="rotation">
      <div class="rotation-head">
        <span class="caption">Rotation</span>
        <span class="muted">${q(i.length, "view")}${a ? ` · ${a} skipped` : ""}</span>
        ${t ? i.length > 1 && !s ? l`<span class="muted hint">Rotation is off: tap a view to show it.</span>` : i.length > 1 ? l`<span class="muted hint">Every ${Lt(Number(((c = this._state("cycle_interval")) == null ? void 0 : c.state) ?? 0))}</span>` : g : l`<span class="muted hint">Changes apply once the display is back.</span>`}
      </div>
      <div class="strip-row">
        <ha-sortable
          draggable-selector=".thumb"
          .disabled=${this.narrow}
          @item-moved=${(h) => {
      h.stopPropagation(), this._setRotation(Ei(i, h.detail.oldIndex, h.detail.newIndex), "reorder the rotation");
    }}
        >
          <div class="strip" role="list">
            ${i.map((h, p) => {
      var A, M;
      const d = e.get(h), u = h === n, m = this._skipped.includes(h), _ = Object.keys(((A = this.device.view_overrides) == null ? void 0 : A[h]) ?? {}).length, b = m ? `${d.name} (skipped when cycling)` : d.name;
      return l`<div class="thumb ${u ? "current" : ""} ${m ? "skipped" : ""}" role="listitem" data-view-id=${h}>
                <button
                  class="reset thumb-button focus-ring"
                  aria-current=${u ? "true" : "false"}
                  aria-label=${t ? `Show ${b} now` : b}
                  title=${u ? `${b} (on screen)` : t ? `Show ${b} now` : b}
                  aria-disabled=${t ? "false" : "true"}
                  @click=${() => t && this._show(h)}
                >
                  ${this.thumbs.get(h) ? l`<img src=${this.thumbs.get(h)} alt="" draggable="false" />` : l`<span class="skeleton"></span>`}
                  <span class="thumb-name ellipsis">${d.name}</span>
                </button>
                ${m ? l`<span class="skip-badge" title="Skipped when cycling"><ha-icon icon="mdi:debug-step-over"></ha-icon></span>` : g}
                ${_ ? l`<span class="override-badge" title="Customized for ${this.device.name} (${q(_, "slot")})"><ha-icon icon="mdi:tune-variant"></ha-icon></span>` : g}
                <gm-menu
                  class="thumb-menu"
                  label="${d.name} actions"
                  .items=${[
        { key: "show", label: "Show now", icon: "mdi:monitor-eye", disabled: u || !t },
        { key: "edit", label: "Edit view", icon: "mdi:pencil" },
        {
          key: "customize",
          label: "Customize for this display",
          icon: "mdi:tune-variant",
          disabled: !((M = d.widgets) != null && M.length)
        },
        { key: "earlier", label: "Move earlier", icon: "mdi:arrow-left", disabled: p === 0 },
        { key: "later", label: "Move later", icon: "mdi:arrow-right", disabled: p === i.length - 1 },
        m ? { key: "cycle", label: "Include when cycling", icon: "mdi:sync" } : { key: "skip", label: "Skip when cycling", icon: "mdi:debug-step-over" },
        { key: "remove", label: "Remove from this display", icon: "mdi:playlist-remove", danger: !0 }
      ]}
                  @action=${(w) => this._thumbAction(h, this._rotation.indexOf(h), w.detail)}
                ></gm-menu>
              </div>`;
    })}
          </div>
        </ha-sortable>
        ${r.length || !i.length ? l`<button
              class="reset add-thumb focus-ring ${i.length ? "" : "wide"}"
              @click=${() => {
      this._adding = /* @__PURE__ */ new Set(), this._addOpen = !0;
    }}
              ?disabled=${!r.length}
            >
              <ha-svg-icon .path=${O.plus}></ha-svg-icon>
              <span>${i.length ? "Add" : "Add views to show on this display"}</span>
              ${i.length ? g : l`<span class="muted">Until then it shows the welcome screen.</span>`}
            </button>` : g}
      </div>
    </div>`;
  }
  _renderAddDialog() {
    const t = this.views.filter((i) => !this._rotation.includes(i.id)), e = (i) => {
      const s = new Set(this._adding);
      s.has(i) ? s.delete(i) : s.add(i), this._adding = s;
    };
    return l`<gm-dialog open heading="Add to ${this.device.name}" @cancel=${() => this._addOpen = !1}>
      <div class="pick-grid">
        ${t.map(
      (i) => l`<label class="pick ${this._adding.has(i.id) ? "on" : ""}">
            <input type="checkbox" .checked=${this._adding.has(i.id)} @change=${() => e(i.id)} />
            ${this.thumbs.get(i.id) ? l`<img src=${this.thumbs.get(i.id)} alt="" />` : l`<span class="skeleton"></span>`}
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
      this._setRotation(Oi(this._rotation, i), "add the views");
    }}
        >Add ${this._adding.size ? q(this._adding.size, "view") : ""}</ha-button
      >
    </gm-dialog>`;
  }
};
T.styles = [
  Me,
  J`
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
N([
  x({ attribute: !1 })
], T.prototype, "hass", 2);
N([
  x({ attribute: !1 })
], T.prototype, "api", 2);
N([
  x({ attribute: !1 })
], T.prototype, "device", 2);
N([
  x({ attribute: !1 })
], T.prototype, "views", 2);
N([
  x({ attribute: !1 })
], T.prototype, "thumbs", 2);
N([
  x({ type: Boolean })
], T.prototype, "narrow", 2);
N([
  f()
], T.prototype, "_rotation", 2);
N([
  f()
], T.prototype, "_skipped", 2);
N([
  f()
], T.prototype, "_addOpen", 2);
N([
  f()
], T.prototype, "_adding", 2);
N([
  f()
], T.prototype, "_brightness", 2);
T = N([
  re("gm-device-card")
], T);
function qi(t, e, i) {
  return t.filter((s) => s.assigned_views.includes(e)).filter((s) => {
    var n, a;
    const r = (n = s.entities) == null ? void 0 : n.animations;
    return r !== void 0 && ((a = i[r]) == null ? void 0 : a.state) === "off";
  }).map((s) => s.name);
}
function Bi(t, e) {
  return t ? "Rendering the animation…" : e ? "Playing the animation." : "";
}
const Fi = (t) => JSON.stringify([t.layout, t.theme, t.widgets, t.custom_slots ?? null]), Gi = (t) => t.animated || t.too_large;
class Ki {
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
      (n) => this.settle(s, { error: U(n) })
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
const Zi = /* @__PURE__ */ new Set(["empty", "html_empty", "unknown_option"]), oe = (t) => `“${String(t)}”`;
function $t(t) {
  return t.charAt(0).toUpperCase() + t.slice(1);
}
function Ne(t) {
  return (t.texts ?? []).map((i, s) => {
    var n;
    const r = (n = t.px) == null ? void 0 : n[s];
    return r ? `${oe(i)} (${r}px over)` : oe(i);
  }).join(", ");
}
function Re(t, e) {
  var s;
  const i = t.option ?? "";
  return ((s = e == null ? void 0 : e.options.find((r) => r.key === i)) == null ? void 0 : s.label) ?? i;
}
function Yi(t, e) {
  return t == null ? `above the maximum (${e})` : e == null ? `below the minimum (${t})` : `outside ${t} to ${e}`;
}
function Xi(t, e = {}) {
  if (Zi.has(t.kind)) return null;
  const { schema: i } = e, s = (n = "") => {
    var a;
    return ((a = e.entityName) == null ? void 0 : a.call(e, n)) ?? n;
  }, r = (n) => ({ severity: "warning", text: n });
  switch (t.kind) {
    case "text_overflow":
      return r(`Text runs off the side of the cell: ${Ne(t)}`);
    case "text_cut":
      return r(`Text is cut off at the top or bottom of the cell: ${Ne(t)}`);
    case "text_ellipsis":
      return r(
        `Text doesn't fit even at the smallest size, so the display cuts it short: ${Ne(t)}`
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
        `${(i == null ? void 0 : i.name) ?? $t(t.widget ?? "This widget")} needs a number, but ${s(t.entity_id)} is ${oe(t.state)}.`
      );
    case "option_value":
      return r(`${Re(t, i)}: ${oe(t.value)} isn't one of its choices.`);
    case "option_not_number":
      return r(`${Re(t, i)}: ${oe(t.value)} isn't a number.`);
    case "option_out_of_range":
      return r(
        `${Re(t, i)}: ${t.value} is ${Yi(t.min, t.max)}.`
      );
    case "unknown_type":
      return t.type ? r(`There is no ${oe(t.type)} widget: the display leaves this cell empty.`) : null;
    case "invalid_options":
      return r("This widget's settings can't be read: the cell shows an error.");
    default:
      return r(`${$t(t.message)}${/[.!?]$/.test(t.message) ? "" : "."}`);
  }
}
function Qi(t, e = () => ({})) {
  const i = /* @__PURE__ */ new Map();
  for (const s of t ?? []) {
    const r = Xi(s, e(s.slot));
    if (!r) continue;
    const n = i.get(s.slot) ?? [];
    n.some((a) => a.text === r.text) || n.push(r), i.set(s.slot, n);
  }
  for (const s of i.values())
    s.sort((r, n) => +(r.severity === "info") - +(n.severity === "info"));
  return i;
}
function es(t) {
  return t != null && t.length ? t.some((e) => e.severity === "warning") ? "warning" : "info" : null;
}
const Xe = 70, Qe = 64, jt = 12, H = 0.015, k = (t) => Math.round(t * 1e4) / 1e4, ts = 0.05;
function xt(t) {
  const e = [...new Set(t)].sort((r, n) => r - n), i = /* @__PURE__ */ new Map();
  let s = 0;
  for (; s < e.length; ) {
    let r = s;
    for (; r + 1 < e.length && e[r + 1] - e[s] <= ts; ) r++;
    const n = e.slice(s, r + 1), a = n[0], o = n[n.length - 1];
    let c = (a + o) / 2;
    a <= 0.02 ? c = 0 : o >= 0.98 && (c = 1), c = k(c);
    for (const h of n) i.set(h, c);
    s = r + 1;
  }
  return i;
}
function is(t) {
  if (!t.length) return [[0, 0, 1, 1]];
  const e = Math.min(...t.map(([p]) => p)), i = Math.min(...t.map(([, p]) => p)), s = Math.max(...t.map(([p, , d]) => p + d)), r = Math.max(...t.map(([, p, , d]) => p + d)), n = s - e || 1, a = r - i || 1, o = t.map(([p, d, u, m]) => {
    const _ = k((p - e) / n), b = k((d - i) / a), A = k((p + u - e) / n), M = k((d + m - i) / a);
    return [_, b, A, M];
  }), c = xt(o.flatMap(([p, , d]) => [p, d])), h = xt(o.flatMap(([, p, , d]) => [p, d]));
  return o.map(([p, d, u, m]) => {
    const _ = c.get(p) ?? p, b = h.get(d) ?? d, A = c.get(u) ?? u, M = h.get(m) ?? m;
    return [_, b, k(Math.max(0.01, A - _)), k(Math.max(0.01, M - b))];
  });
}
function je(t, e, i, s = 2) {
  const r = t[e];
  return !r || t.length + (s - 1) > jt ? !1 : r[2] * i / s >= Xe;
}
function Ie(t, e, i, s = 2) {
  const r = t[e];
  return !r || t.length + (s - 1) > jt ? !1 : r[3] * i / s >= Qe;
}
function ss(t, e, i, s, r = 2) {
  const n = e[i];
  if (!n) return t;
  const [a, o, c, h] = n, p = [];
  for (let _ = 0; _ < r; _++)
    if (s === "h") {
      const b = k(a + c * _ / r), A = _ === r - 1 ? k(a + c) : k(a + c * (_ + 1) / r);
      p.push([b, o, k(A - b), h]);
    } else {
      const b = k(o + h * _ / r), A = _ === r - 1 ? k(o + h) : k(o + h * (_ + 1) / r);
      p.push([a, b, c, k(A - b)]);
    }
  const d = r - 1, u = [...e.slice(0, i), ...p, ...e.slice(i + 1)], m = t.widgets.map(
    (_) => _.slot > i ? { ..._, slot: _.slot + d } : _
  );
  return {
    ...t,
    layout: "custom",
    custom_slots: u,
    widgets: m
  };
}
function wt(t, e = "aligned") {
  if (e === "cell") {
    const n = [];
    for (let a = 0; a < t.length; a++) {
      const [o, c, h, p] = t[a];
      for (let d = 0; d < t.length; d++) {
        if (a === d) continue;
        const [u, m, _, b] = t[d], A = Math.abs(c - m) < H && Math.abs(p - b) < H, M = Math.abs(o - u) < H && Math.abs(h - _) < H;
        A && Math.abs(o + h - u) < H ? n.push({ axis: "v", pos: k(o + h), before: [a], after: [d], span: [c, k(c + p)] }) : M && Math.abs(c + p - m) < H && n.push({ axis: "h", pos: k(c + p), before: [a], after: [d], span: [o, k(o + h)] });
      }
    }
    return n;
  }
  const i = /* @__PURE__ */ new Set(), s = /* @__PURE__ */ new Set();
  for (const [n, a, o, c] of t)
    n + o < 1 - H && i.add(k(n + o)), a + c < 1 - H && s.add(k(a + c));
  const r = [];
  for (const n of i) {
    const a = [], o = [];
    if (t.forEach((c, h) => {
      Math.abs(c[0] + c[2] - n) < H ? a.push(h) : Math.abs(c[0] - n) < H && o.push(h);
    }), a.length && o.length) {
      const c = [...a, ...o], h = Math.min(...c.map((d) => t[d][1])), p = Math.max(...c.map((d) => t[d][1] + t[d][3]));
      r.push({ axis: "v", pos: n, before: a, after: o, span: [h, p] });
    }
  }
  for (const n of s) {
    const a = [], o = [];
    if (t.forEach((c, h) => {
      Math.abs(c[1] + c[3] - n) < H ? a.push(h) : Math.abs(c[1] - n) < H && o.push(h);
    }), a.length && o.length) {
      const c = [...a, ...o], h = Math.min(...c.map((d) => t[d][0])), p = Math.max(...c.map((d) => t[d][0] + t[d][2]));
      r.push({ axis: "h", pos: n, before: a, after: o, span: [h, p] });
    }
  }
  return r;
}
function rs(t, e, i, s, r, n) {
  const a = i.axis === "v" ? Xe / r : Qe / n;
  let o = 0, c = 1;
  for (const u of i.before) {
    const m = i.axis === "v" ? e[u][0] : e[u][1];
    o = Math.max(o, m + a);
  }
  for (const u of i.after) {
    const m = i.axis === "v" ? e[u][0] + e[u][2] : e[u][1] + e[u][3];
    c = Math.min(c, m - a);
  }
  if (o > c) return { view: t, pos: i.pos };
  const h = Math.round(s * 20) / 20, p = k(Math.max(o, Math.min(c, h))), d = e.map((u) => [...u]);
  for (const u of i.before)
    i.axis === "v" ? d[u][2] = k(p - d[u][0]) : d[u][3] = k(p - d[u][1]);
  for (const u of i.after)
    if (i.axis === "v") {
      const m = d[u][0] + d[u][2];
      d[u][0] = p, d[u][2] = k(m - p);
    } else {
      const m = d[u][1] + d[u][3];
      d[u][1] = p, d[u][3] = k(m - p);
    }
  return {
    view: {
      ...t,
      layout: "custom",
      custom_slots: d
    },
    pos: p
  };
}
function ns(t, e, i, s) {
  const r = e[i], n = e[s];
  if (!r || !n || i === s) return { view: t, selectedSlot: i };
  const a = Math.min(i, s), o = Math.max(i, s), c = k(Math.min(r[0], n[0])), h = k(Math.min(r[1], n[1])), p = k(Math.max(r[0] + r[2], n[0] + n[2])), d = k(Math.max(r[1] + r[3], n[1] + n[3])), u = [c, h, k(p - c), k(d - h)], m = e.map((w, F) => F === a ? u : w).filter((w, F) => F !== o), _ = t.widgets.find((w) => w.slot === i && w.type), b = t.widgets.find((w) => w.slot === s && w.type), A = _ ?? b, M = t.widgets.filter((w) => w.slot !== i && w.slot !== s).map((w) => w.slot > o ? { ...w, slot: w.slot - 1 } : w);
  return A && M.push({ ...A, slot: a }), {
    view: {
      ...t,
      layout: "custom",
      custom_slots: m,
      widgets: M
    },
    selectedSlot: a
  };
}
function as(t, e, i) {
  return e.filter((s) => s.assigned_views.includes(i)).filter((s) => {
    const r = s.width ?? 240, n = s.height ?? 240;
    return t.some(([, , a, o]) => a * r < Xe || o * n < Qe);
  }).map((s) => s.name);
}
const os = {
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
}, ls = {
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
}, It = {
  sizes: os,
  samples: ls
}, Ut = It.sizes, cs = It.samples;
function kt(t, e) {
  return [t < 100, e < 100, Math.min(t, e) < 130];
}
function Vt(t, e) {
  const i = kt(t, e);
  let s = "", r = 1 / 0;
  for (const [n, [a, o]] of Object.entries(Ut)) {
    const h = kt(a, o).filter((p, d) => p !== i[d]).length * 10 + Math.abs(Math.log(t / a)) + Math.abs(Math.log(e / o));
    h < r && (s = n, r = h);
  }
  return s;
}
function hs(t, e, i, s, r) {
  const n = cs[i];
  return !n || !(s > 0) || !(r > 0) ? null : `${t}/${n}_${Vt(s, r)}.png?v=${encodeURIComponent(e)}`;
}
function ds(t) {
  return Ut[t];
}
function ps(t) {
  if (!t || t.length !== 3) return "#000000";
  const [e, i, s] = t;
  return `#${[e, i, s].map((r) => Math.max(0, Math.min(255, r)).toString(16).padStart(2, "0")).join("")}`;
}
function St(t) {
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
    const n = Math.min(255, parseInt(s[1], 10)), a = Math.min(255, parseInt(s[2], 10)), o = Math.min(255, parseInt(s[3], 10));
    return [n, a, o];
  }
  const r = e.match(
    /^rgb\s*\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i
  );
  if (r) {
    const n = Math.min(255, parseInt(r[1], 10)), a = Math.min(255, parseInt(r[2], 10)), o = Math.min(255, parseInt(r[3], 10));
    return [n, a, o];
  }
  return null;
}
const us = () => ({ value: 0, color: [255, 255, 0] }), gs = () => ({ entity_id: "", target: 100 }), vs = () => ({ entity_id: "" });
function ms(t, e, i) {
  const s = t.visible_when;
  return s ? Object.entries(s).every(([r, n]) => {
    const a = e.find((c) => c.key === r);
    if (!a) return !0;
    const o = (i == null ? void 0 : i[r]) ?? a.default;
    return n.some((c) => c === o);
  }) : !0;
}
function _s(t, e) {
  return t.filter((i) => ms(i, t, e));
}
var fs = Object.defineProperty, bs = Object.getOwnPropertyDescriptor, $e = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? bs(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && fs(e, i, r), r;
};
const ys = (() => {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC", "Europe/London", "Europe/Paris", "America/New_York", "Asia/Tokyo"];
  }
})(), At = (t) => Array.isArray(t) && t.length === 3 && t.every((e) => typeof e == "number");
let se = class extends V {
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
    const t = _s(this.schema.options ?? [], this.widget.options), e = t.filter((s) => s.type === "boolean"), i = t.filter((s) => s.type !== "boolean");
    return l`
      ${i.map((s) => this._field(s))}
      ${e.length ? l`<div class="toggles" role="group" aria-label="Show">
            ${e.map((s) => this._toggle(s))}
          </div>` : g}
    `;
  }
  _value(t) {
    var e;
    return ((e = this.widget.options) == null ? void 0 : e[t.key]) ?? t.default;
  }
  _toggle(t) {
    const e = `opt-${t.key}`;
    return l`<label class="toggle" for=${e}>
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
    return l`<ha-select
      .label=${t}
      .value=${e}
      .options=${i}
      @selected=${(n) => {
      const a = Ye(n.detail, r);
      a !== void 0 && a !== e && s(a);
    }}
      @closed=${(n) => n.stopPropagation()}
    >
      ${i.map((n) => l`<mwc-list-item value=${n.value}>${n.label}</mwc-list-item>`)}
    </ha-select>`;
  }
  _field(t) {
    const e = this._value(t);
    switch (t.type) {
      case "select": {
        const i = (t.options ?? []).map((s) => ({ value: s, label: s }));
        return l`<div class="field">
          ${this._select(t.label, String(e ?? ""), i, (s) => this._emit(t.key, s))}
        </div>`;
      }
      case "number":
        return l`<div class="field">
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
        return l`<div class="field">
          <ha-input
            .label=${t.label}
            .value=${e ?? ""}
            .placeholder=${t.placeholder ?? ""}
            @input=${(i) => this._emit(t.key, i.target.value)}
          ></ha-input>
        </div>`;
      case "textarea":
        return l`<div class="field">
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
        return l`<div class="field">
          <ha-icon-picker
            .hass=${this.hass}
            .label=${t.label}
            .value=${e ?? ""}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-icon-picker>
        </div>`;
      case "entity":
        return l`<div class="field">
          <ha-selector
            .hass=${this.hass}
            .selector=${{ entity: {} }}
            .value=${e ?? ""}
            .label=${t.label}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-selector>
        </div>`;
      case "color":
        return l`<div class="field">
          ${this._color(t.label, At(e) ? e : void 0, (i) => this._emit(t.key, i), !0)}
        </div>`;
      case "timezone": {
        const i = [
          { value: "", label: "Home Assistant default" },
          ...ys.map((s) => ({ value: s, label: s }))
        ];
        return l`<div class="field">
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
        return g;
    }
  }
  /**
   * Swatch + hex. Unset is not a colour: the device uses the theme's
   * semantic colour, so it shows hatched as "Theme default" (issue #170).
   */
  _color(t, e, i, s) {
    const r = e ? ps(e) : "", n = (a) => {
      const o = St(a.target.value);
      o && i(o);
    };
    return l`<div class="color">
      <label class="swatch ${r ? "" : "unset"}" style=${r ? `background:${r}` : ""} title="Pick a colour">
        <input type="color" .value=${r || "#ffffff"} @input=${n} aria-label="${t} colour" />
      </label>
      <ha-input
        class="grow"
        .label=${t}
        .value=${r}
        placeholder="Theme default"
        @change=${(a) => {
      const o = a.target.value.trim();
      if (!o) return s ? i(void 0) : void 0;
      const c = St(o);
      c && i(c);
    }}
      ></ha-input>
      ${s && r ? l`<ha-icon-button .path=${O.close} label="Use the theme's colour" @click=${() => i(void 0)}></ha-icon-button>` : g}
    </div>`;
  }
  _thresholds(t, e) {
    const i = (s) => this._emit(t.key, s);
    return l`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map(
      (s, r) => l`<div class="threshold">
          <ha-input
            class="threshold-value"
            type="number"
            label="From"
            .value=${String(s.value)}
            @input=${(n) => {
        const a = [...e];
        a[r] = { ...s, value: parseFloat(n.target.value) || 0 }, i(a);
      }}
          ></ha-input>
          ${this._color("Colour", s.color, (n) => {
        const a = [...e];
        a[r] = { ...s, color: n ?? s.color }, i(a);
      }, !1)}
          <ha-icon-button .path=${O.delete} label="Remove" @click=${() => i(e.filter((n, a) => a !== r))}></ha-icon-button>
        </div>`
    )}
      <ha-button appearance="plain" size="s" @click=${() => i([...e, us()])}>
        <ha-svg-icon slot="start" .path=${O.plus}></ha-svg-icon>Add Threshold
      </ha-button>
    </div>`;
  }
  _rows(t, e, i, s, r, n) {
    const a = (c) => this._emit(t.key, c), o = (c) => {
      const h = new Set(this._expanded);
      h.has(c) ? h.delete(c) : h.add(c), this._expanded = h;
    };
    return l`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map((c, h) => {
      const p = `${i}-${h}`, d = this._expanded.has(p), u = (_) => {
        const b = [...e];
        b[h] = { ...c, ..._ }, a(b);
      }, m = ki(c, this._friendly, "New entity");
      return l`<div class="array-item ${d ? "open" : ""}">
          <div class="array-item-header">
            <button class="reset grow row" aria-expanded=${d ? "true" : "false"} @click=${() => o(p)}>
              ${c.entity_id ? l`<ha-state-icon .hass=${this.hass} .stateObj=${this.hass.states[c.entity_id]}></ha-state-icon>` : l`<ha-icon icon="mdi:plus-circle-outline"></ha-icon>`}
              <span class="array-item-title ellipsis grow ${c.entity_id ? "" : "muted"}">${m}</span>
            </button>
            <ha-icon-button .path=${O.up} label="Move up" .disabled=${h === 0} @click=${() => a(fe(e, h, -1))}></ha-icon-button>
            <ha-icon-button .path=${O.down} label="Move down" .disabled=${h === e.length - 1} @click=${() => a(fe(e, h, 1))}></ha-icon-button>
            <ha-icon-button .path=${O.delete} label="Remove" @click=${() => a(e.filter((_, b) => b !== h))}></ha-icon-button>
          </div>
          <div class="array-item-content ${d ? "" : "collapsed"}">${n(c, u)}</div>
        </div>`;
    })}
      <ha-button
        appearance="plain"
        size="s"
        @click=${() => {
      a([...e, r()]), this._expanded = /* @__PURE__ */ new Set([...this._expanded, `${i}-${e.length}`]);
    }}
      >
        <ha-svg-icon slot="start" .path=${O.plus}></ha-svg-icon>${s}
      </ha-button>
    </div>`;
  }
  _entity(t, e) {
    return l`<ha-selector
      .hass=${this.hass}
      .selector=${{ entity: {} }}
      .value=${t}
      .label=${"Entity"}
      @value-changed=${(i) => e(i.detail.value ?? "")}
    ></ha-selector>`;
  }
  _statusEntities(t, e) {
    return this._rows(t, e, "status", "Add Status Entity", vs, (i, s) => l`
      ${this._entity(i.entity_id, (r) => s({ entity_id: r }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(r) => s({ label: r.target.value })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(r) => s({ icon: r.detail.value || void 0 })}></ha-icon-picker>
    `);
  }
  _progressItems(t, e) {
    return this._rows(t, e, "progress", "Add Progress Item", gs, (i, s) => l`
      ${this._entity(i.entity_id, (r) => s({ entity_id: r }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(r) => s({ label: r.target.value })}></ha-input>
      <ha-input type="number" label="Target" .value=${i.target !== void 0 ? String(i.target) : "100"} @input=${(r) => s({ target: parseFloat(r.target.value) || 100 })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(r) => s({ icon: r.detail.value || void 0 })}></ha-icon-picker>
      ${this._color("Colour", At(i.color) ? i.color : void 0, (r) => s({ color: r }), !0)}
    `);
  }
};
se.styles = [
  Me,
  J`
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
$e([
  x({ attribute: !1 })
], se.prototype, "hass", 2);
$e([
  x({ attribute: !1 })
], se.prototype, "schema", 2);
$e([
  x({ attribute: !1 })
], se.prototype, "widget", 2);
$e([
  f()
], se.prototype, "_expanded", 2);
se = $e([
  re("gm-widget-options")
], se);
var $s = Object.defineProperty, xs = Object.getOwnPropertyDescriptor, $ = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? xs(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && $s(e, i, r), r;
};
const Ue = "__shared__", ws = 3, Dt = ["values", "home", "time", "history", "pictures", "custom"];
let y = class extends V {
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
    }, this._stillUrl = null, this._animationUrl = null, this._themeTiles = /* @__PURE__ */ new Map(), this._width = 1200, this._dragFrom = null, this._selectedDeviceId = null, this._overridesDraft = {}, this._savedOverrides = "{}", this._previewWidth = 240, this._previewHeight = 240, this._activeDragDiv = null, this._hoveredDiv = null, this._hoveredSlot = null, this._hoveredSeam = null, this._undoStack = [], this._splitPreview = null, this._mergePreview = null, this._disabledSplitHint = null, this._onKeyDown = (t) => {
      if ((t.metaKey || t.ctrlKey) && !t.shiftKey && t.key.toLowerCase() === "z") {
        const e = t.target;
        if (e && (e.tagName === "INPUT" || e.tagName === "TEXTAREA")) return;
        this._undoStack.length && (t.preventDefault(), this._undo());
      }
    }, this._queue = new mi(
      (t) => this.api.render(t, {
        problems: !0,
        width: this._previewWidth,
        height: this._previewHeight,
        ...this._renderScope()
      }),
      (t) => {
        const e = t.result !== this._preview.result;
        e && (this._stillUrl = t.result ? vt(t.result) : null), this._preview = t, e && t.result && this._autoplay.still(t.result.animatable);
      }
    ), this._animations = new Ki(), this._autoplay = new Ji({
      fetch: (t) => this.api.render(t, {
        animate: !0,
        width: this._previewWidth,
        height: this._previewHeight,
        ...this._renderScope()
      }),
      onChange: (t) => {
        var e;
        t.result !== this._animation.result && (this._animationUrl = (e = t.result) != null && e.animated ? vt(t.result) : null), this._animation = t;
      },
      key: (t) => this._scopeKey(t),
      cache: this._animations,
      keep: Gi
    }), this._resize = new ResizeObserver((t) => {
      var e;
      this._width = ((e = t[0]) == null ? void 0 : e.contentRect.width) ?? this._width;
    }), this._themeGeneration = 0;
  }
  _renderScope() {
    return this._selectedDeviceId ? {
      entryId: this._selectedDeviceId,
      overrides: this._cleanedOverrides(this._selectedDeviceId)
    } : {};
  }
  _scopeKey(t) {
    const e = this._renderScope();
    return `${this._previewWidth}x${this._previewHeight}:${Fi(t)}|${e.entryId ?? ""}|${JSON.stringify(e.overrides ?? {})}`;
  }
  /** True when the shared view or any display's overrides differ from saved. */
  get dirty() {
    return JSON.stringify(this._draft) !== this._saved || JSON.stringify(this._allCleanedOverrides()) !== this._savedOverrides;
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
    for (const [n, a] of Object.entries(e)) {
      const o = {};
      (s = a.entity_id) != null && s.trim() && (o.entity_id = a.entity_id.trim()), (r = a.label) != null && r.trim() && (o.label = a.label.trim()), Object.keys(o).length && (i[n] = o);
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
      for (const [a, o] of Object.entries(r))
        n[a] = { ...o };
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
    const a = { ...r };
    Object.keys(n).length ? a[s] = n : delete a[s];
    const o = { ...this._overridesDraft };
    Object.keys(a).length ? o[t] = a : delete o[t], this._overridesDraft = o, this._autoplay.edit(this._draft), this._queue.request(this._draft);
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
  _defaultPreviewSize(t) {
    const i = this.devices.find((s) => s.assigned_views.includes(t)) ?? this.devices[0];
    return [(i == null ? void 0 : i.width) ?? 240, (i == null ? void 0 : i.height) ?? 240];
  }
  _previewSizes() {
    const t = /* @__PURE__ */ new Map();
    t.set("240x240", [240, 240]);
    for (const e of this.devices) {
      const i = e.width ?? 240, s = e.height ?? 240;
      t.set(`${i}x${s}`, [i, s]);
    }
    return [...t.values()];
  }
  _setPreviewSize(t, e) {
    t === this._previewWidth && e === this._previewHeight || (this._previewWidth = t, this._previewHeight = e, this._autoplay.edit(this._draft), this._queue.now(this._draft));
  }
  willUpdate(t) {
    var e;
    if (t.has("view") && this.view && this.view.id !== ((e = this._draft) == null ? void 0 : e.id)) {
      this._draft = we(this.view), this._saved = JSON.stringify(this._draft), this._undoStack = [], this._splitPreview = null, this._mergePreview = null, this._slot = 0, this._initOverrides(this.view.id), this._selectedDeviceId = this.initialDeviceId && this.devices.some(
        (r) => r.entry_id === this.initialDeviceId && r.assigned_views.includes(this.view.id)
      ) ? this.initialDeviceId : null;
      const [i, s] = this._defaultPreviewSize(this._draft.id);
      this._previewWidth = i, this._previewHeight = s, this._autoplay.edit(this._draft), this._queue.now(this._draft);
    }
  }
  connectedCallback() {
    super.connectedCallback(), this._stopMinute = Ht(() => {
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
    window.removeEventListener("keydown", this._onKeyDown), (t = this._stopMinute) == null || t.call(this), this._queue.dispose(), this._autoplay.dispose(), this._animations.clear(), this._resize.disconnect(), clearTimeout(this._themeTimer), this._themeGeneration += 1, super.disconnectedCallback();
  }
  // ---- edits ---------------------------------------------------------------
  get _slotCount() {
    var t;
    return this._draft.layout === "custom" && ((t = this._draft.custom_slots) != null && t.length) ? this._draft.custom_slots.length : Fe(this.config, this._draft.layout);
  }
  _logicalRects() {
    var e, i;
    if (this._draft.layout === "custom" && ((e = this._draft.custom_slots) != null && e.length))
      return this._draft.custom_slots;
    const t = ((i = this.config.layout_types[this._draft.layout]) == null ? void 0 : i.rects) ?? [[0, 0, 1, 1]];
    return is(t);
  }
  _splitCell(t, e, i = 2) {
    const s = this._logicalRects();
    (e === "h" ? je(s, t, this._previewWidth, i) : Ie(s, t, this._previewHeight, i)) && (this._splitPreview = null, this._slot = t, this._edit(ss(this._draft, s, t, e, i)));
  }
  _mergePair(t, e) {
    const i = this._logicalRects();
    this._mergePreview = null;
    const { view: s, selectedSlot: r } = ns(this._draft, i, t, e);
    this._slot = r, this._edit(s);
  }
  _undo() {
    if (!this._undoStack.length) return;
    const t = this._undoStack[this._undoStack.length - 1];
    this._undoStack = this._undoStack.slice(0, -1), this._splitPreview = null, this._mergePreview = null, this._draft = t, this._slot = Math.min(this._slot, this._slotCount - 1), this._autoplay.edit(t), this._queue.now(t), this._tab === "view" && this._scheduleThemeTiles();
  }
  _startDividerDrag(t, e) {
    t.stopPropagation(), t.preventDefault();
    const i = t.currentTarget.closest(".overlay");
    if (!i) return;
    const s = we(this._draft);
    let r = !1;
    const n = this._logicalRects();
    let a = { ...e }, o = n;
    this._activeDragDiv = a;
    const c = (p) => {
      const d = i.getBoundingClientRect(), u = e.axis === "v" ? (p.clientX - d.left) / d.width : (p.clientY - d.top) / d.height, { view: m, pos: _ } = rs(
        this._draft,
        o,
        a,
        u,
        this._previewWidth,
        this._previewHeight
      );
      _ !== a.pos && m.custom_slots && (r = !0, a = { ...a, pos: _ }, o = m.custom_slots, this._activeDragDiv = a, this._edit(m, { render: !1, record: !1 }));
    }, h = () => {
      this._activeDragDiv = null, window.removeEventListener("pointermove", c), window.removeEventListener("pointerup", h), window.removeEventListener("pointercancel", h), r && (this._undoStack = [...this._undoStack.slice(-39), s], this._autoplay.edit(this._draft), this._queue.now(this._draft));
    };
    window.addEventListener("pointermove", c), window.addEventListener("pointerup", h), window.addEventListener("pointercancel", h);
  }
  _edit(t, { render: e = !0, record: i = !0 } = {}) {
    i && this._draft && (this._undoStack = [...this._undoStack.slice(-39), we(this._draft)]), this._draft = t, e && (this._autoplay.edit(t), this._queue.request(t)), this._tab === "view" && this._scheduleThemeTiles();
  }
  _select(t) {
    this._slot = Math.max(0, Math.min(t, this._slotCount - 1)), this._changingType = !1, this._tab = "widget";
  }
  _pickType(t) {
    const e = t === "clock" ? { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone } : {};
    this._edit(_i(this._draft, this._slot, t, e)), this._changingType = !1;
  }
  _setLayout(t) {
    const e = { ...this._draft, layout: t };
    t !== "custom" && delete e.custom_slots, this._edit(e), this._slot = Math.min(this._slot, Fe(this.config, t) - 1);
  }
  // ---- animation ---------------------------------------------------------------
  // ---- save / leave ----------------------------------------------------------
  _notify(t) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message: t }, bubbles: !0, composed: !0 })
    );
  }
  async _save() {
    if (this._saving) return;
    const t = this._draft, e = JSON.stringify(t) !== this._saved, i = this._allCleanedOverrides(), s = JSON.parse(this._savedOverrides), r = this._assignedDevices.filter(
      (n) => JSON.stringify(i[n.entry_id] ?? {}) !== JSON.stringify(s[n.entry_id] ?? {})
    );
    this._saving = !0;
    try {
      e && (await this.api.updateView(t), this._saved = JSON.stringify(t), this.dispatchEvent(new CustomEvent("saved", { detail: we(t) })));
      for (const n of r)
        await this.api.setViewOverrides(
          n.entry_id,
          t.id,
          i[n.entry_id] ?? {}
        );
      r.length && (this._savedOverrides = JSON.stringify(i), this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: !0, composed: !0 }))), this._notify(`Saved "${t.name}"`);
    } catch (n) {
      this._notify(`Couldn't save "${t.name}": ${U(n)}`);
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
    await We(s, 2, async (r) => {
      if (t === this._themeGeneration)
        try {
          const n = await this.api.render({ ...e, theme: r });
          if (t !== this._themeGeneration) return;
          this._themeTiles = new Map(this._themeTiles).set(i(r), qe(n.image));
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
    if (!this._draft) return g;
    const t = this._width < 900;
    return l`
      <div class="toolbar editor-header">
        <ha-icon-button .path=${O.back} label="Back" @click=${() => this.requestLeave()}></ha-icon-button>
        <input
          class="title-input"
          aria-label="View name"
          .value=${this._draft.name}
          @input=${(e) => this._edit({ ...this._draft, name: e.target.value }, { render: !1 })}
        />
        ${this.dirty ? l`<span class="unsaved" title="Unsaved changes"
              ><span class="dot"></span><span class="unsaved-text">Unsaved changes</span></span
            >` : g}
        <ha-button
          appearance="plain"
          size="s"
          ?disabled=${!this._undoStack.length}
          title="Undo last change (⌘Z)"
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
          <div class="stage">${this._renderStage(t)}</div>
          <div class="inspector">${this._renderInspector()}</div>
        </div>
      </div>
      ${this._discardOpen ? l`<gm-dialog open heading="Discard unsaved changes?" @cancel=${() => this._discardOpen = !1}>
            Your edits to "${this._draft.name}" haven't been saved.
            <ha-button slot="actions" appearance="plain" @click=${() => this._discardOpen = !1}>Keep editing</ha-button>
            <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._leave()}>Discard</ha-button>
          </gm-dialog>` : g}
    `;
  }
  _screenSize(t) {
    if (t) {
      const e = Math.min(400, window.innerHeight * 0.42);
      return Math.round(Math.max(160, Math.min(this._width * 0.8, e)));
    }
    return this._width >= 1100 ? 480 : 360;
  }
  /** Apply the same visual outer padding & inter-cell gap that CustomLayout paints. */
  _insetCustomRects(t) {
    const e = this._previewWidth || 240, i = this._previewHeight || 240, s = 2 / e, r = 2 / i, n = 1 - 2 * s, a = 1 - 2 * r, o = 4 / e, c = 4 / i, h = 2e-3;
    return t.map(([p, d, u, m]) => {
      const _ = s + p * n + (p > h ? o : 0), b = r + d * a + (d > h ? c : 0), A = s + (p + u) * n - (p + u < 1 - h ? o : 0), M = r + (d + m) * a - (d + m < 1 - h ? c : 0);
      return [_, b, Math.max(0.01, A - _), Math.max(0.01, M - b)];
    });
  }
  _rects() {
    var i, s, r, n, a, o;
    const t = this._slotCount;
    if (this._activeDragDiv && this._draft.layout === "custom" && ((i = this._draft.custom_slots) != null && i.length))
      return this._insetCustomRects(this._draft.custom_slots.slice(0, t));
    const e = (s = this._preview.result) == null ? void 0 : s.slots;
    if (e && e.length === t) {
      const c = ((r = this._preview.result) == null ? void 0 : r.width) || this._previewWidth || 240, h = ((n = this._preview.result) == null ? void 0 : n.height) || this._previewHeight || 240;
      return e.map(([p, d, u, m]) => [p / c, d / h, (u - p) / c, (m - d) / h]);
    }
    return this._draft.layout === "custom" && ((a = this._draft.custom_slots) != null && a.length) ? this._insetCustomRects(this._draft.custom_slots.slice(0, t)) : (((o = this.config.layout_types[this._draft.layout]) == null ? void 0 : o.rects) ?? []).slice(0, t);
  }
  _slotName(t) {
    const e = Q(this._draft, t), i = e != null && e.type ? this.config.widget_types[e.type] : void 0, s = i ? [i.name, e == null ? void 0 : e.label].filter(Boolean).join(", ") : "Empty";
    return `Slot ${t + 1}: ${s}`;
  }
  /** What the last still found wrong with each cell, phrased for the editor. */
  _cellProblems() {
    var t;
    return Qi((t = this._preview.result) == null ? void 0 : t.problems, (e) => {
      var s;
      const i = (s = Q(this._draft, e)) == null ? void 0 : s.type;
      return {
        schema: i ? this.config.widget_types[i] : void 0,
        entityName: (r) => {
          var a;
          const n = (a = this.hass.states[r]) == null ? void 0 : a.attributes.friendly_name;
          return typeof n == "string" && n ? n : void 0;
        }
      };
    });
  }
  /** The selected cell's problems, one alert per severity. */
  _renderProblems(t) {
    return t != null && t.length ? ["warning", "info"].map((e) => {
      const i = t.filter((s) => s.severity === e);
      return i.length ? l`<ha-alert class="cell-problems" alert-type=${e}>
        ${i.length === 1 ? i[0].text : l`<ul>
              ${i.map((s) => l`<li>${s.text}</li>`)}
            </ul>`}
      </ha-alert>` : g;
    }) : g;
  }
  _overlayKeys(t) {
    const e = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[t.key];
    if (e === void 0) return;
    t.preventDefault();
    const i = (this._slot + e + this._slotCount) % this._slotCount;
    this._select(i), this.updateComplete.then(
      () => {
        var s;
        return (s = this.renderRoot.querySelectorAll(".slot-hit")[i]) == null ? void 0 : s.focus();
      }
    );
  }
  /** The "Animated" badge while the GIF plays, and the state for screen readers. */
  _renderAnimationState() {
    var i;
    if (!((i = this._preview.result) != null && i.animatable)) return g;
    const { result: t, loading: e } = this._animation;
    return l`
      ${t != null && t.animated ? l`<span class="anim-badge" aria-hidden="true"
            ><ha-svg-icon .path=${O.play}></ha-svg-icon>Animated</span
          >` : g}
      <span class="sr-only" aria-live="polite">${Bi(e, !!(t != null && t.animated))}</span>
    `;
  }
  /** What the display does with the animation, only when it matters. */
  _renderAnimationAlerts() {
    var r;
    const { result: t, loading: e, error: i } = this._animation;
    if (!((r = this._preview.result) != null && r.animatable)) return g;
    const s = qi(this.devices, this._draft.id, this.hass.states);
    return l`
      ${i && !e ? l`<ha-alert alert-type="error" title="Animation failed">
            ${i}
            <ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>
          </ha-alert>` : g}
      ${t && t.animatable && !t.animated ? l`<ha-alert alert-type="warning">
            ${t.too_large && t.gif_bytes !== null ? `The animation is ${_t(t.gif_bytes)}, over the display's ${_t(t.max_bytes)} upload limit, so the display shows this still frame instead. A shorter loop or less movement makes it smaller.` : "The animation couldn't be rendered, so the display shows this still frame instead."}
            ${t.too_large ? g : l`<ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>`}
          </ha-alert>` : g}
      ${s.length ? l`<ha-alert alert-type="info">
            Animations are off on ${s.join(", ")}, so ${s.length === 1 ? "it shows" : "they show"}
            this view as a still. Turn on the Animations switch to play it there.
          </ha-alert>` : g}
    `;
  }
  _renderDisplayScope() {
    const t = this._assignedDevices;
    if (!t.length) return g;
    if (t.length > ws) {
      const e = [
        { value: Ue, label: "Shared (all displays)" },
        ...t.map((r) => {
          const n = Object.keys(this._cleanedOverrides(r.entry_id)).length;
          return {
            value: r.entry_id,
            label: n ? `${r.name} · customized` : r.name
          };
        })
      ], i = e.map((r) => r.value), s = this._selectedDeviceId ?? Ue;
      return l`<ha-select
        class="scope-select"
        label="Display"
        .value=${s}
        .options=${e}
        @selected=${(r) => {
        const n = Ye(r.detail, i);
        n && n !== s && this._selectDevice(n === Ue ? null : n);
      }}
        @closed=${(r) => r.stopPropagation()}
      >
        ${e.map((r) => l`<mwc-list-item value=${r.value}>${r.label}</mwc-list-item>`)}
      </ha-select>`;
    }
    return l`<div class="display-scope" role="radiogroup" aria-label="Display scope">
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
      return l`<button
          type="button"
          role="radio"
          aria-checked=${i ? "true" : "false"}
          class="reset scope-pill ${i ? "active" : ""}"
          @click=${() => this._selectDevice(e.entry_id)}
        >
          <ha-icon icon="mdi:monitor"></ha-icon>
          <span class="ellipsis">${e.name}</span>
          ${s ? l`<span class="scope-dot" title="Customized"></span>` : g}
        </button>`;
    })}
    </div>`;
  }
  _renderCellLayoutControls() {
    if (this._draft.layout !== "custom") return g;
    const t = as(this._logicalRects(), this.devices, this._draft.id);
    return t.length ? l`<ha-alert alert-type="warning">
      Some cells in this custom layout are under 70×64 px on ${t.join(", ")} and may
      look cramped there.
    </ha-alert>` : g;
  }
  _renderStage(t) {
    const e = this._screenSize(t), i = yi(this._draft, this._slotCount), s = this._animationUrl || this._stillUrl, r = this._draft.widgets.every((o) => !o.type), n = this._cellProblems(), a = this._selectedDeviceId ? this._cleanedOverrides(this._selectedDeviceId) : {};
    return l`
      <div class="stage-inner">
        ${this._renderDisplayScope()}
        <gm-screen
          .src=${s}
          .size=${e}
          .width=${this._previewWidth}
          .height=${this._previewHeight}
          img-class="preview-image"
          alt="Preview of ${this._draft.name}"
          ?busy=${this._preview.loading || this._animation.loading}
          ?dim=${!!(this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview)}
        >
          <div
            class="overlay ${this._activeDragDiv || this._hoveredDiv || this._splitPreview || this._mergePreview ? "previewing" : ""} ${this._hoveredSlot !== null && this._hoveredSlot !== this._slot ? "hovering-other" : ""}"
            role="listbox"
            aria-label="Slots"
            @keydown=${this._overlayKeys}
            @mouseleave=${() => {
      this._hoveredSlot = null, this._hoveredSeam = null, this._hoveredDiv = null, this._splitPreview = null, this._mergePreview = null, this._disabledSplitHint = null;
    }}
          >
            ${this._rects().map(([o, c, h, p], d) => {
      var M;
      const u = Q(this._draft, d), m = d === this._slot, _ = n.get(d) ?? [], b = es(_), A = !!a[String(d)];
      return l`<button
                class="slot-hit ${m ? "selected" : ""} ${u != null && u.type ? "" : "empty"} ${this._dragFrom !== null && this._dragFrom !== d ? "drop" : ""}"
                style="left:${o * 100}%;top:${c * 100}%;width:${h * 100}%;height:${p * 100}%"
                role="option"
                aria-selected=${m ? "true" : "false"}
                aria-label=${b ? `${this._slotName(d)}, ${q(_.length, "problem")}` : this._slotName(d)}
                title=${b ? _.map((w) => w.text).join(`
`) : g}
                tabindex=${m ? 0 : -1}
                draggable=${u != null && u.type && !this._selectedDeviceId ? "true" : "false"}
                @mouseenter=${() => {
        this._hoveredSlot = d, this._hoveredDiv = null, this._hoveredSeam = null, this._mergePreview = null, this._disabledSplitHint = null;
      }}
                @click=${() => this._select(d)}
                @dragstart=${(w) => {
        var F;
        this._selectedDeviceId || (this._dragFrom = d, (F = w.dataTransfer) == null || F.setData("text/plain", String(d)));
      }}
                @dragend=${() => this._dragFrom = null}
                @dragover=${(w) => w.preventDefault()}
                @drop=${(w) => {
        w.preventDefault(), !this._selectedDeviceId && this._dragFrom !== null && this._dragFrom !== d && (this._edit(mt(this._draft, this._dragFrom, d)), this._slot = d), this._dragFrom = null;
      }}
              >
                ${u != null && u.type ? g : l`<ha-svg-icon .path=${O.plus}></ha-svg-icon>`}
                ${A ? l`<span class="slot-override-dot" title="Customized for ${((M = this._selectedDevice) == null ? void 0 : M.name) ?? "this display"}"></span>` : g}
                ${b ? l`<span class="slot-problem ${b}" aria-hidden="true"
                      ><ha-icon
                        .icon=${b === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
                      ></ha-icon
                    ></span>` : g}
              </button>`;
    })}
            ${(() => {
      if (this._selectedDeviceId) return g;
      const o = this._logicalRects(), c = this._rects(), h = wt(o, "cell"), p = wt(o, "aligned").filter(
        (v) => v.before.length > 1 || v.after.length > 1
      ), d = (v) => v.axis === "v" ? `left:${v.pos * 100}%;top:${v.span[0] * 100}%;height:${(v.span[1] - v.span[0]) * 100}%` : `top:${v.pos * 100}%;left:${v.span[0] * 100}%;width:${(v.span[1] - v.span[0]) * 100}%`, u = this._hoveredSlot ?? this._slot, m = c[u], _ = o[u], b = _ ? Math.round(_[2] * this._previewWidth) : 0, A = _ ? Math.round(_[3] * this._previewHeight) : 0, M = o.length >= 12, w = je(o, u, this._previewWidth, 2), F = je(o, u, this._previewWidth, 3), de = Ie(o, u, this._previewHeight, 2), Wt = Ie(o, u, this._previewHeight, 3), et = M ? "Maximum 12 cells reached" : `Too narrow to split (${b}px wide; needs ≥140px)`, tt = M ? "Maximum 12 cells reached" : `Too short to split (${A}px tall; needs ≥128px)`, R = this._splitPreview, L = R ? c[R.slot] : null, it = 4 / (this._previewWidth || 240), st = 4 / (this._previewHeight || 240), qt = R && L ? Array.from({ length: R.parts }, (v, S) => {
        const C = S / R.parts, P = (S + 1) / R.parts;
        if (R.axis === "h") {
          const xe = L[0] + L[2] * C + (S > 0 ? it : 0), Oe = L[0] + L[2] * P - (S < R.parts - 1 ? it : 0);
          return `left:${xe * 100}%;top:${L[1] * 100}%;width:${Math.max(0.01, Oe - xe) * 100}%;height:${L[3] * 100}%`;
        }
        const E = L[1] + L[3] * C + (S > 0 ? st : 0), j = L[1] + L[3] * P - (S < R.parts - 1 ? st : 0);
        return `left:${L[0] * 100}%;top:${E * 100}%;width:${L[2] * 100}%;height:${Math.max(0.01, j - E) * 100}%`;
      }) : [], ne = this._mergePreview;
      let Ce = "";
      if (ne && c[ne[0]] && c[ne[1]]) {
        const v = c[ne[0]], S = c[ne[1]], C = Math.min(v[0], S[0]), P = Math.min(v[1], S[1]), E = Math.max(v[0] + v[2], S[0] + S[2]), j = Math.max(v[1] + v[3], S[1] + S[3]);
        Ce = `left:${C * 100}%;top:${P * 100}%;width:${(E - C) * 100}%;height:${(j - P) * 100}%`;
      }
      const Ee = !ne && !R ? this._activeDragDiv ?? this._hoveredDiv : null, rt = (v) => {
        const S = v.map((I) => c[I]).filter(Boolean);
        if (!S.length) return null;
        const C = Math.min(...S.map((I) => I[0])), P = Math.min(...S.map((I) => I[1])), E = Math.max(...S.map((I) => I[0] + I[2])), j = Math.max(...S.map((I) => I[1] + I[3])), xe = Math.round((E - C) * this._previewWidth), Oe = Math.round((j - P) * this._previewHeight);
        return {
          style: `left:${C * 100}%;top:${P * 100}%;width:${(E - C) * 100}%;height:${(j - P) * 100}%`,
          dim: `${xe}×${Oe}`
        };
      }, Bt = Ee ? [rt(Ee.before), rt(Ee.after)].filter(
        (v) => v !== null
      ) : [];
      let Z = null;
      return this._activeDragDiv || (this._mergePreview ? Z = { text: "Click to merge these two cells" } : this._splitPreview ? Z = {
        text: `Click to split into ${this._splitPreview.parts} ${this._splitPreview.axis === "h" ? "columns" : "rows"}`
      } : this._disabledSplitHint ? Z = { text: this._disabledSplitHint, disabled: !0 } : this._hoveredDiv && (Z = {
        text: this._hoveredDiv.before.length > 1 || this._hoveredDiv.after.length > 1 ? "Drag to resize entire seam" : "Drag to resize this cell edge"
      })), l`
                ${R ? qt.map((v) => l`<div class="ghost-merge-box" style=${v}></div>`) : g}
                ${Ce ? l`<div class="ghost-merge-box" style=${Ce}></div>` : g}
                ${Bt.map(
        (v) => l`<div class="ghost-merge-box" style=${v.style}>
                    ${this._activeDragDiv ? l`<span class="resize-dim">${v.dim}</span>` : g}
                  </div>`
      )}
                ${this._activeDragDiv ? l`<div
                      class="layout-divider dragging ${this._activeDragDiv.axis}"
                      style=${d(this._activeDragDiv)}
                    ></div>` : g}
                ${m && !this._activeDragDiv && !this._hoveredDiv ? l`<div
                      class="cell-split-pill"
                      style="left:${(m[0] + m[2]) * 100}%;top:${m[1] * 100}%"
                      @pointerdown=${(v) => v.stopPropagation()}
                    >
                      <button
                        type="button"
                        class="reset pill-icon ${w ? "" : "disabled"}"
                        aria-disabled=${w ? "false" : "true"}
                        aria-label=${w ? "Split into 2 columns" : et}
                        @mouseenter=${() => {
        w ? (this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "h", parts: 2 }) : this._disabledSplitHint = et;
      }}
                        @mouseleave=${() => {
        this._splitPreview = null, this._disabledSplitHint = null;
      }}
                        @click=${() => {
        w && this._splitCell(u, "h", 2);
      }}
                      >Split ⬌</button>
                      ${F ? l`<button
                            type="button"
                            class="reset pill-icon"
                            aria-label="Split into 3 columns"
                            @mouseenter=${() => {
        this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "h", parts: 3 };
      }}
                            @mouseleave=${() => this._splitPreview = null}
                            @click=${() => this._splitCell(u, "h", 3)}
                          >3⬌</button>` : g}
                      <button
                        type="button"
                        class="reset pill-icon ${de ? "" : "disabled"}"
                        aria-disabled=${de ? "false" : "true"}
                        aria-label=${de ? "Split into 2 rows" : tt}
                        @mouseenter=${() => {
        de ? (this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "v", parts: 2 }) : this._disabledSplitHint = tt;
      }}
                        @mouseleave=${() => {
        this._splitPreview = null, this._disabledSplitHint = null;
      }}
                        @click=${() => {
        de && this._splitCell(u, "v", 2);
      }}
                      >Split ⬍</button>
                      ${Wt ? l`<button
                            type="button"
                            class="reset pill-icon"
                            aria-label="Split into 3 rows"
                            @mouseenter=${() => {
        this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "v", parts: 3 };
      }}
                            @mouseleave=${() => this._splitPreview = null}
                            @click=${() => this._splitCell(u, "v", 3)}
                          >3⬍</button>` : g}
                    </div>` : g}
                ${h.map((v) => {
        const S = `${v.axis}:${Math.round(v.pos * 100)}`, C = this._mergePreview !== null && this._mergePreview[0] === v.before[0] && this._mergePreview[1] === v.after[0], P = this._hoveredSeam === S;
        return l`<div
                    class="layout-divider ${v.axis} ${P ? "seam-hint" : ""} ${C ? "merging-hide-line" : ""}"
                    style=${d(v)}
                    role="separator"
                    aria-orientation=${v.axis === "v" ? "vertical" : "horizontal"}
                    aria-label="Drag to resize this cell edge"
                    @mouseenter=${() => {
          this._hoveredSeam = S, this._hoveredDiv = v;
        }}
                    @mouseleave=${() => {
          this._hoveredDiv = null, this._mergePreview = null, this._hoveredSeam === S && (this._hoveredSeam = null);
        }}
                    @pointerdown=${(E) => this._startDividerDrag(E, v)}
                  >
                    <button
                      type="button"
                      class="reset merge-chip"
                      aria-label="Merge these two cells"
                      @pointerdown=${(E) => E.stopPropagation()}
                      @mouseenter=${() => this._mergePreview = [v.before[0], v.after[0]]}
                      @mouseleave=${() => this._mergePreview = null}
                      @click=${(E) => {
          E.stopPropagation(), this._mergePair(v.before[0], v.after[0]);
        }}
                    >
                      ${v.axis === "v" ? "⇄" : "⇅"}
                    </button>
                  </div>`;
      })}
                ${p.map((v) => {
        const S = `${v.axis}:${Math.round(v.pos * 100)}`, C = h.some(
          (j) => j.axis === v.axis && Math.abs(j.pos - v.pos) < 0.015
        ), P = this._hoveredSeam === S, E = C && P;
        return l`<div
                    class="layout-divider full-seam ${v.axis} ${P ? "active-seam" : ""}"
                    style=${d(v)}
                  >
                    <div
                      class="junction-hit ${v.axis} ${C ? "" : "full"} ${E ? "hint" : ""}"
                      role="separator"
                      aria-orientation=${v.axis === "v" ? "vertical" : "horizontal"}
                      aria-label="Drag to resize entire seam"
                      @mouseenter=${() => {
          this._hoveredSeam = S, this._hoveredDiv = v;
        }}
                      @mouseleave=${() => {
          this._hoveredDiv = null, this._hoveredSeam === S && (this._hoveredSeam = null);
        }}
                      @pointerdown=${(j) => this._startDividerDrag(j, v)}
                    >
                      ${C ? l`<span class="seam-chip" aria-hidden="true"
                            >${v.axis === "v" ? "⇔" : "⇕"}</span
                          >` : g}
                    </div>
                  </div>`;
      })}
                ${Z ? l`<div
                      class="action-hint ${Z.disabled ? "disabled" : ""}"
                      role="status"
                      aria-live="polite"
                    >
                      ${Z.text}
                    </div>` : g}
              `;
    })()}
          </div>
          ${this._renderAnimationState()}
          <div slot="empty" class="screen-empty">
            ${this._preview.error ? g : l`<ha-spinner size="s"></ha-spinner>`}
          </div>
        </gm-screen>
        ${this._renderAnimationAlerts()}
        ${this._renderCellLayoutControls()}
        ${this._previewSizes().length > 1 ? l`<div class="size-toggle" role="group" aria-label="Preview size">
              ${this._previewSizes().map(
      ([o, c]) => l`<button
                  type="button"
                  class="reset size-pill ${o === this._previewWidth && c === this._previewHeight ? "active" : ""}"
                  @click=${() => this._setPreviewSize(o, c)}
                >
                  ${o}×${c}
                </button>`
    )}
            </div>` : g}
        <div class="stage-caption">
          ${r ? l`<p><strong>Pick a cell to add a widget.</strong></p>
                <p class="muted">An empty view shows a clock on the display.</p>` : l`<p class="muted">
                ${t ? "Tap" : "Click"} a cell to edit it${t ? "" : ", drag one onto another to swap"}.
              </p>`}
        </div>
        ${this._preview.error ? l`<ha-alert alert-type="error" title="Preview failed">
              ${this._preview.error}
              <ha-button slot="action" appearance="plain" size="s" @click=${() => this._queue.now(this._draft)}>Retry</ha-button>
            </ha-alert>` : g}
        ${i.length ? l`<ha-alert alert-type="warning">
              ${q(i.length, "widget")} ${i.length === 1 ? "doesn't" : "don't"} fit
              this layout and ${i.length === 1 ? "is" : "are"} hidden.
              <ha-button
                slot="action"
                appearance="plain"
                size="s"
                @click=${() => this._edit($i(this._draft, this._slotCount))}
                >Remove hidden widgets</ha-button
              >
            </ha-alert>` : g}
      </div>
    `;
  }
  _renderInspector() {
    const t = (e, i) => l`<button
      role="tab"
      class="reset tab ${this._tab === e ? "active" : ""}"
      aria-selected=${this._tab === e ? "true" : "false"}
      @click=${() => {
      this._tab = e, e === "view" && this._scheduleThemeTiles();
    }}
    >
      ${i}
    </button>`;
    return l`
      <ha-card outlined>
        <div class="tabs" role="tablist">
          ${t("widget", `Slot ${this._slot + 1}`)} ${t("view", "Layout & theme")}
        </div>
        <div class="panel" role="tabpanel">
          ${this._tab === "widget" ? this._renderWidgetTab() : this._renderViewTab()}
        </div>
      </ha-card>
    `;
  }
  _renderWidgetTab() {
    const t = Q(this._draft, this._slot), e = t != null && t.type ? this.config.widget_types[t.type] : void 0;
    if (this._selectedDevice)
      return this._renderDisplayOverrideTab(this._selectedDevice, t, e);
    if (!(t != null && t.type) || !e || this._changingType) {
      const i = this._changingType ? void 0 : this._cellProblems().get(this._slot);
      return l`${this._renderProblems(i)}${this._renderPicker(t == null ? void 0 : t.type)}`;
    }
    return this._renderWidget(t, e);
  }
  _renderDisplayOverrideTab(t, e, i) {
    var d;
    const s = this._slot, n = (this._overridesDraft[t.entry_id] ?? {})[String(s)] ?? {}, a = Object.keys(this._cleanedOverrides(t.entry_id)).length > 0, o = !!(n.entity_id || n.label), c = (e == null ? void 0 : e.entity_id) || (typeof ((d = e == null ? void 0 : e.options) == null ? void 0 : d.entity_id) == "string" ? e.options.entity_id : void 0), h = !!(i != null && i.needs_entity) || !!c || (e == null ? void 0 : e.type) === "html" || (e == null ? void 0 : e.type) === "text", p = (i == null ? void 0 : i.uses_label) !== !1;
    return l`
      <div class="override-banner">
        <div class="override-banner-text">
          <strong>${t.name}</strong>
          <span class="muted">Overrides apply to this display only. Leave blank to inherit from the shared view.</span>
        </div>
        ${a ? l`<ha-button
              size="s"
              appearance="plain"
              @click=${() => this._resetDeviceOverrides(t.entry_id)}
              >Reset all</ha-button
            >` : g}
      </div>
      ${this._renderProblems(this._cellProblems().get(s))}
      ${this._renderMiniMap()}
      ${!(e != null && e.type) || !i ? l`<p class="muted">
            This slot is empty. Switch back to <strong>Shared</strong> to add a widget.
          </p>` : l`
            <div class="widget-head">
              ${this._badge(i)}
              <div class="widget-title">
                <strong>${i.name}</strong>
                <span class="muted">Slot ${s + 1} · ${t.name}</span>
              </div>
              ${o ? l`<ha-button
                    size="s"
                    appearance="plain"
                    @click=${() => this._setSlotOverride(t.entry_id, s, {
      entity_id: void 0,
      label: void 0
    })}
                    >Reset slot</ha-button
                  >` : g}
            </div>
            ${h ? l`<ha-selector
                  class="entity-field"
                  .hass=${this.hass}
                  .selector=${{
      entity: i.entity_domains ? { domain: i.entity_domains } : {}
    }}
                  .value=${n.entity_id ?? ""}
                  .label=${c ? `Entity (default: ${c})` : "Entity"}
                  .required=${!1}
                  @value-changed=${(u) => this._setSlotOverride(t.entry_id, s, {
      entity_id: u.detail.value || void 0
    })}
                ></ha-selector>` : g}
            ${p ? l`<ha-input
                  class="label-input"
                  label=${e.label ? `Label (default: ${e.label})` : "Label override"}
                  hint="Optional. Supports templates like {{ display.area_name }}."
                  .value=${n.label ?? ""}
                  @input=${(u) => this._setSlotOverride(t.entry_id, s, {
      label: u.target.value || void 0
    })}
                ></ha-input>` : g}
          `}
    `;
  }
  _badge(t, e = 40) {
    const i = ft[(t == null ? void 0 : t.category) ?? "custom"] ?? ft.custom;
    return l`<span class="icon-badge" style="--size:${e}px;--badge-color:${i}"
      ><ha-icon .icon=${(t == null ? void 0 : t.icon) ?? "mdi:widgets"}></ha-icon
    ></span>`;
  }
  _renderPicker(t) {
    const e = Object.entries(this.config.widget_types), i = Dt.map((h) => ({
      category: h,
      items: e.filter(([, p]) => (p.category ?? "custom") === h)
    })).filter((h) => h.items.length), s = e.filter(([, h]) => h.category && !Dt.includes(h.category));
    s.length && i.push({ category: "custom", items: s });
    const [, , r, n] = this._rects()[this._slot] ?? [0, 0, 1, 1], [a, o] = [r * this._previewWidth, n * this._previewHeight], c = ds(Vt(a, o));
    return l`
      <div class="picker-head">
        <div>
          <h3>${t ? "Change widget" : `Add a widget to slot ${this._slot + 1}`}</h3>
          <p class="muted">${t ? "The entity and label carry over." : "Pick what this cell shows."}</p>
        </div>
        ${t ? l`<ha-button appearance="plain" @click=${() => this._changingType = !1}>Cancel</ha-button>` : g}
      </div>
      ${i.map(
      (h) => l`<div class="group">
          <div class="group-title">${Mi[h.category] ?? "Other"}</div>
          <div class="tiles">
            ${h.items.map(
        ([p, d]) => l`<button
                class="reset tile focus-ring ${p === t ? "current" : ""}"
                aria-label=${d.name}
                @click=${() => this._pickType(p)}
              >
                ${this._renderTilePreview(p, d, a, o, c)}
                <span class="tile-text">
                  <span class="tile-name">${d.name}</span>
                  <span class="tile-desc">${d.description ?? ""}</span>
                </span>
              </button>`
      )}
          </div>
        </div>`
    )}
    `;
  }
  _renderTilePreview(t, e, i, s, r) {
    const n = hs(this.previews.url, this.previews.version, t, i, s), a = n && !this._brokenPreviews.has(n);
    return l`<span class="tile-preview">
      ${a ? l`<img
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
    return t.length < 2 ? g : l`<div class="position">
      <span class="caption">Position</span>
      <div class="minimap" role="group" aria-label="Move to slot">
        ${t.map(
      ([e, i, s, r], n) => l`<button
            class="reset mini ${n === this._slot ? "here" : ""}"
            style="left:${e * 100}%;top:${i * 100}%;width:${s * 100}%;height:${r * 100}%"
            aria-label=${n === this._slot ? `Slot ${n + 1} (here)` : `Move to slot ${n + 1}`}
            title=${n === this._slot ? "Here" : `Move to slot ${n + 1} (swaps)`}
            @click=${() => {
        n !== this._slot && (this._edit(mt(this._draft, this._slot, n)), this._slot = n);
      }}
          ></button>`
    )}
      </div>
    </div>`;
  }
  _renderWidget(t, e) {
    var s;
    const i = this._slot;
    return l`
      <div class="widget-head">
        ${this._badge(e)}
        <div class="grow">
          <h3>${e.name}</h3>
          <p class="muted ellipsis">${e.description ?? ""}</p>
        </div>
        <ha-button appearance="plain" size="s" @click=${() => this._changingType = !0}>Change</ha-button>
        <gm-menu
          .items=${[{ key: "clear", label: "Clear slot", icon: "mdi:close-circle-outline", danger: !0 }]}
          @action=${() => this._edit(bi(this._draft, i))}
        ></gm-menu>
      </div>
      ${this._renderProblems(this._cellProblems().get(i))}
      ${this._renderMiniMap()}
      ${e.needs_entity ? l`<ha-selector
            class="entity-field"
            .hass=${this.hass}
            .selector=${{ entity: e.entity_domains ? { domain: e.entity_domains } : {} }}
            .value=${t.entity_id ?? ""}
            .label=${"Entity"}
            .required=${!0}
            @value-changed=${(r) => this._edit(Be(this._draft, i, { entity_id: r.detail.value || void 0 }))}
          ></ha-selector>` : g}
      ${e.uses_label === !1 ? g : l`<ha-input
            class="label-input"
            label="Label"
            hint="Optional. Supports templates."
            .value=${t.label ?? ""}
            @input=${(r) => this._edit(Be(this._draft, i, { label: r.target.value }))}
          ></ha-input>`}
      ${(s = e.options) != null && s.length ? l`<gm-widget-options
            .hass=${this.hass}
            .schema=${e}
            .widget=${t}
            @option-change=${(r) => this._edit(fi(this._draft, i, r.detail.key, r.detail.value))}
          ></gm-widget-options>` : g}
    `;
  }
  _renderViewTab() {
    const t = Object.entries(this.config.layout_types);
    return l`
      <div class="group">
        <div class="group-title">Layout</div>
        <div class="layout-tiles" role="radiogroup" aria-label="Layout">
          ${t.map(
      ([e, i]) => l`<button
              class="reset layout-tile focus-ring ${this._draft.layout === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.layout === e ? "true" : "false"}
              aria-label=${i.name}
              title="${i.name} · ${q(i.slots, "slot")}"
              @click=${() => this._setLayout(e)}
            >
              <svg viewBox="0 0 1 1" aria-hidden="true">
                ${i.rects.map(
        ([s, r, n, a]) => si`<rect x=${s + 0.01} y=${r + 0.01} width=${Math.max(n - 0.02, 0.01)} height=${Math.max(a - 0.02, 0.01)} rx="0.04"></rect>`
      )}
              </svg>
              <span class="tile-name">${i.name}</span>
              <span class="tile-desc">${q(i.slots, "slot")}</span>
            </button>`
    )}
        </div>
      </div>
      <div class="group">
        <div class="group-title">Theme</div>
        <div class="theme-tiles" role="radiogroup" aria-label="Theme">
          ${Object.entries(this.config.themes).map(([e, i]) => {
      const s = this._themeTile(e);
      return l`<button
              class="reset theme-tile focus-ring ${this._draft.theme === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.theme === e ? "true" : "false"}
              aria-label=${i}
              @click=${() => this._edit({ ...this._draft, theme: e })}
            >
              ${s ? l`<img src=${s} alt="" />` : l`<span class="skeleton"></span>`}
              <span class="tile-name">${i}</span>
            </button>`;
    })}
        </div>
      </div>
    `;
  }
};
y.styles = [
  Me,
  J`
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
      .cell-split-bar {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 6px;
        margin-top: 8px;
      }
      .cell-split-btn {
        padding: 4px 10px;
        border-radius: 6px;
        font-size: 12px;
        background: var(--secondary-background-color);
        border: 1px solid var(--divider-color);
        color: var(--primary-text-color);
        cursor: pointer;
      }
      .cell-split-btn:hover:not(:disabled) {
        border-color: var(--primary-color);
      }
      .cell-split-btn.active {
        background: var(--primary-color);
        border-color: var(--primary-color);
        color: var(--text-primary-color, #fff);
      }
      .cell-split-btn:disabled {
        opacity: 0.4;
        cursor: not-allowed;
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
        transition: opacity 0.14s ease, transform 0.14s ease, background 0.14s ease, border-color 0.14s ease;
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
      .layout-divider:hover .merge-chip {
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
      .ghost-split-line {
        position: absolute;
        z-index: 8;
        pointer-events: none;
      }
      .ghost-split-line.v {
        width: 0;
        border-left: 2px dashed var(--primary-color);
        transform: translateX(-1px);
      }
      .ghost-split-line.h {
        height: 0;
        border-top: 2px dashed var(--primary-color);
        transform: translateY(-1px);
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
      .size-toggle {
        display: inline-flex;
        gap: 4px;
        margin-top: 8px;
        padding: 3px;
        border-radius: 999px;
        background: var(--secondary-background-color);
        border: 1px solid var(--divider-color);
      }
      .size-pill {
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        color: var(--secondary-text-color);
        cursor: pointer;
      }
      .size-pill.active {
        background: var(--primary-color);
        color: var(--text-primary-color, #fff);
        font-weight: 500;
      }
    `
];
$([
  x({ attribute: !1 })
], y.prototype, "hass", 2);
$([
  x({ attribute: !1 })
], y.prototype, "config", 2);
$([
  x({ attribute: !1 })
], y.prototype, "api", 2);
$([
  x({ attribute: !1 })
], y.prototype, "view", 2);
$([
  x({ attribute: !1 })
], y.prototype, "devices", 2);
$([
  x({ attribute: !1 })
], y.prototype, "initialDeviceId", 2);
$([
  x({ attribute: !1 })
], y.prototype, "previews", 2);
$([
  f()
], y.prototype, "_draft", 2);
$([
  f()
], y.prototype, "_saved", 2);
$([
  f()
], y.prototype, "_slot", 2);
$([
  f()
], y.prototype, "_tab", 2);
$([
  f()
], y.prototype, "_changingType", 2);
$([
  f()
], y.prototype, "_brokenPreviews", 2);
$([
  f()
], y.prototype, "_saving", 2);
$([
  f()
], y.prototype, "_discardOpen", 2);
$([
  f()
], y.prototype, "_preview", 2);
$([
  f()
], y.prototype, "_animation", 2);
$([
  f()
], y.prototype, "_themeTiles", 2);
$([
  f()
], y.prototype, "_width", 2);
$([
  f()
], y.prototype, "_dragFrom", 2);
$([
  f()
], y.prototype, "_selectedDeviceId", 2);
$([
  f()
], y.prototype, "_overridesDraft", 2);
$([
  f()
], y.prototype, "_savedOverrides", 2);
$([
  f()
], y.prototype, "_previewWidth", 2);
$([
  f()
], y.prototype, "_previewHeight", 2);
$([
  f()
], y.prototype, "_activeDragDiv", 2);
$([
  f()
], y.prototype, "_hoveredDiv", 2);
$([
  f()
], y.prototype, "_hoveredSlot", 2);
$([
  f()
], y.prototype, "_hoveredSeam", 2);
$([
  f()
], y.prototype, "_undoStack", 2);
$([
  f()
], y.prototype, "_splitPreview", 2);
$([
  f()
], y.prototype, "_mergePreview", 2);
$([
  f()
], y.prototype, "_disabledSplitHint", 2);
y = $([
  re("gm-view-editor")
], y);
var ks = Object.defineProperty, Ss = Object.getOwnPropertyDescriptor, z = (t, e, i, s) => {
  for (var r = s > 1 ? void 0 : s ? Ss(e, i) : e, n = t.length - 1, a; n >= 0; n--)
    (a = t[n]) && (r = (s ? a(e, i, r) : a(r)) || r);
  return s && r && ks(e, i, r), r;
};
const Ve = (t) => JSON.stringify([t.layout, t.theme, t.widgets]), As = 3e4;
let D = class extends V {
  constructor() {
    super(...arguments), this.narrow = !1, this._config = null, this._views = [], this._devices = [], this._loadError = null, this._editing = null, this._editingDeviceId = null, this._thumbs = /* @__PURE__ */ new Map(), this._failedThumbs = /* @__PURE__ */ new Set(), this._createOpen = !1, this._newName = "", this._creating = !1, this._createError = null, this._deleting = null, this._width = 1200, this._api = new vi(() => this.hass), this._thumbKeys = /* @__PURE__ */ new Map(), this._watched = /* @__PURE__ */ new Map(), this._thumbsRefreshing = !1, this._resize = new ResizeObserver((t) => {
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
    super.connectedCallback(), window.addEventListener("beforeunload", this._warnBeforeUnload), document.addEventListener("visibilitychange", this._onVisible), this._resize.observe(this), this._stopMinute = Ht(() => this._refreshThumbs());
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
          const a = this.hass.states[n];
          this._watched.has(n) && this._watched.get(n) !== a && (s = !0), this._watched.set(n, a);
        }
      s && this._refreshDevices();
    }
  }
  updated(t) {
    t.has("_devices") && this._syncRecheck();
  }
  /** Re-check devices/list periodically, only while a display isn't loaded. */
  _syncRecheck() {
    const t = this.isConnected && Ci(this._devices);
    t && !this._recheck ? this._recheck = setInterval(() => {
      document.visibilityState === "visible" && this._refreshDevices();
    }, As) : !t && this._recheck && (clearInterval(this._recheck), this._recheck = void 0);
  }
  get _editor() {
    var t;
    return ((t = this.renderRoot) == null ? void 0 : t.querySelector("gm-view-editor")) ?? null;
  }
  // ---- data ------------------------------------------------------------------------
  _notify(t) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message: t }, bubbles: !0, composed: !0 })
    );
  }
  async _load() {
    try {
      const [t, e, i] = await Promise.all([
        this._api.config(),
        this._api.views(),
        this._api.devices()
      ]);
      this._config = t, this._views = e, this._devices = i, this._loadError = null, this._renderThumbs();
    } catch (t) {
      this._loadError = U(t);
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
    const t = this._views.filter((e) => this._thumbKeys.get(e.id) !== Ve(e));
    for (const e of t) this._thumbKeys.set(e.id, Ve(e));
    await We(t, 3, async (e) => {
      try {
        const i = await this._api.render(e);
        if (this._thumbs = new Map(this._thumbs).set(e.id, qe(i.image)), this._failedThumbs.has(e.id)) {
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
    document.visibilityState !== "visible" || this._editing || this._thumbsRefreshing || (this._thumbsRefreshing = !0, We([...this._views], 3, async (t) => {
      const e = Ve(t);
      try {
        const i = await this._api.render(t);
        this._thumbKeys.get(t.id) === e && (this._thumbs = new Map(this._thumbs).set(t.id, qe(i.image)));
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
        this._createError = `Couldn't create the view: ${U(e)}`;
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
      this._notify(`Couldn't duplicate "${t.name}": ${U(e)}`);
    }
  }
  async _delete(t) {
    this._deleting = null;
    try {
      await this._api.deleteView(t.id), this._views = this._views.filter((e) => e.id !== t.id), this._notify(`Deleted "${t.name}"`), this._refreshDevices();
    } catch (e) {
      this._notify(`Couldn't delete "${t.name}": ${U(e)}`);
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
    return this._editing && this._config ? l`<gm-view-editor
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
      ></gm-view-editor>` : l`
      <div class="toolbar">
        <ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>
        <div class="title">GeekMagic</div>
      </div>
      <div class="content">${this._renderMain()}</div>
      ${this._config ? l`<ha-button class="fab" variant="brand" appearance="accent" size="l" @click=${this._openCreate}>
            <ha-svg-icon slot="start" .path=${O.plus}></ha-svg-icon>Add view
          </ha-button>` : g}
      ${this._renderCreateDialog()} ${this._renderDeleteDialog()}
    `;
  }
  _renderMain() {
    if (this._loadError)
      return l`<div class="page">
        <ha-alert alert-type="error" title="Couldn't load GeekMagic">
          ${this._loadError}
          <ha-button slot="action" appearance="plain" @click=${() => this._load()}>Retry</ha-button>
        </ha-alert>
      </div>`;
    if (!this._config)
      return l`<div class="loading"><ha-spinner></ha-spinner></div>`;
    const t = this._width < 700;
    return l`<div class="page ${t ? "narrow" : ""}">
      <section>
        <h2 class="section-title">
          ${this._devices.length === 1 ? "Display" : "Displays"}
          ${this._devices.length > 1 ? l`<span class="count">${this._devices.length}</span>` : g}
        </h2>
        ${this._devices.length ? l`<div class="devices">
              ${this._devices.map(
      (e) => l`<gm-device-card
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
            </div>` : l`<ha-alert alert-type="info" title="No displays yet">
              Add your GeekMagic display in
              <a href="/config/integrations/integration/geekmagic">Settings → Devices &amp; services</a>,
              then pick the views it shows here.
            </ha-alert>`}
      </section>
      <section>
        <h2 class="section-title">Views <span class="count">${this._views.length}</span></h2>
        ${this._views.length ? l`<div class="views">${this._views.map((e) => this._renderViewCard(e))}</div>` : l`<div class="empty">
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
    return l`<ha-card outlined class="view-card" @click=${() => this._editing = t}>
      <button class="reset preview focus-ring" aria-label="Edit ${t.name}">
        ${e ? l`<img src=${e} alt="" />` : this._failedThumbs.has(t.id) ? l`<span class="thumb-failed"><ha-icon icon="mdi:image-broken-variant"></ha-icon></span>` : l`<span class="skeleton"></span>`}
      </button>
      <div class="view-info">
        <div class="grow">
          <h3 class="ellipsis">${t.name}</h3>
          <div class="meta ellipsis">${wi(this._config, t)}</div>
          <div class="meta ellipsis on ${i.length ? "assigned" : ""}">
            ${i.length ? l`<ha-icon icon="mdi:monitor"></ha-icon>${i.length === 1 ? i[0].name : q(i.length, "display")}` : "Not on any display"}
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
    if (!this._createOpen) return g;
    const t = () => {
      this._creating || (this._createOpen = !1);
    };
    return l`<gm-dialog open heading="New view" @cancel=${t}>
      <ha-input
        class="create-view-name"
        label="Name"
        .value=${this._newName}
        @input=${(e) => this._newName = e.target.value}
        @keydown=${(e) => {
      e.key === "Enter" && this._create();
    }}
      ></ha-input>
      ${this._createError ? l`<ha-alert alert-type="error">${this._createError}</ha-alert>` : g}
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
    if (!t) return g;
    const e = this._devicesShowing(t.id);
    return l`<gm-dialog open heading='Delete "${t.name}"?' @cancel=${() => this._deleting = null}>
      ${e.length ? l`It will be removed from the rotation of ${e.map((i) => i.name).join(", ")}. This can't be undone.` : "This can't be undone."}
      <ha-button slot="actions" appearance="plain" @click=${() => this._deleting = null}>Cancel</ha-button>
      <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._delete(t)}>Delete</ha-button>
    </gm-dialog>`;
  }
};
D.styles = [
  Me,
  J`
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
z([
  x({ attribute: !1 })
], D.prototype, "hass", 2);
z([
  x({ type: Boolean })
], D.prototype, "narrow", 2);
z([
  x({ attribute: !1 })
], D.prototype, "route", 2);
z([
  x({ attribute: !1 })
], D.prototype, "panel", 2);
z([
  f()
], D.prototype, "_config", 2);
z([
  f()
], D.prototype, "_views", 2);
z([
  f()
], D.prototype, "_devices", 2);
z([
  f()
], D.prototype, "_loadError", 2);
z([
  f()
], D.prototype, "_editing", 2);
z([
  f()
], D.prototype, "_editingDeviceId", 2);
z([
  f()
], D.prototype, "_thumbs", 2);
z([
  f()
], D.prototype, "_failedThumbs", 2);
z([
  f()
], D.prototype, "_createOpen", 2);
z([
  f()
], D.prototype, "_newName", 2);
z([
  f()
], D.prototype, "_creating", 2);
z([
  f()
], D.prototype, "_createError", 2);
z([
  f()
], D.prototype, "_deleting", 2);
z([
  f()
], D.prototype, "_width", 2);
D = z([
  re("geekmagic-panel")
], D);
export {
  D as GeekMagicPanel
};
