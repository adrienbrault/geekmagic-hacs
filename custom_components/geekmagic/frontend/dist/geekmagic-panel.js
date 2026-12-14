/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const Ae = globalThis, Ze = Ae.ShadowRoot && (Ae.ShadyCSS === void 0 || Ae.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Ye = Symbol(), ot = /* @__PURE__ */ new WeakMap();
let Et = class {
  constructor(e, i, s) {
    if (this._$cssResult$ = !0, s !== Ye) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = i;
  }
  get styleSheet() {
    let e = this.o;
    const i = this.t;
    if (Ze && e === void 0) {
      const s = i !== void 0 && i.length === 1;
      s && (e = ot.get(i)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), s && ot.set(i, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Gt = (t) => new Et(typeof t == "string" ? t : t + "", void 0, Ye), J = (t, ...e) => {
  const i = t.length === 1 ? t[0] : e.reduce((s, n, r) => s + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(n) + t[r + 1], t[0]);
  return new Et(i, t, Ye);
}, Jt = (t, e) => {
  if (Ze) t.adoptedStyleSheets = e.map((i) => i instanceof CSSStyleSheet ? i : i.styleSheet);
  else for (const i of e) {
    const s = document.createElement("style"), n = Ae.litNonce;
    n !== void 0 && s.setAttribute("nonce", n), s.textContent = i.cssText, t.appendChild(s);
  }
}, lt = Ze ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let i = "";
  for (const s of e.cssRules) i += s.cssText;
  return Gt(i);
})(t) : t;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const { is: Kt, defineProperty: Zt, getOwnPropertyDescriptor: Yt, getOwnPropertyNames: Xt, getOwnPropertySymbols: Qt, getPrototypeOf: ei } = Object, G = globalThis, ct = G.trustedTypes, ti = ct ? ct.emptyScript : "", Ne = G.reactiveElementPolyfillSupport, ue = (t, e) => t, Oe = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? ti : null;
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
} }, Xe = (t, e) => !Kt(t, e), dt = { attribute: !0, type: String, converter: Oe, reflect: !1, useDefault: !1, hasChanged: Xe };
Symbol.metadata ?? (Symbol.metadata = Symbol("metadata")), G.litPropertyMetadata ?? (G.litPropertyMetadata = /* @__PURE__ */ new WeakMap());
let ae = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ?? (this.l = [])).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, i = dt) {
    if (i.state && (i.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((i = Object.create(i)).wrapped = !0), this.elementProperties.set(e, i), !i.noAccessor) {
      const s = Symbol(), n = this.getPropertyDescriptor(e, s, i);
      n !== void 0 && Zt(this.prototype, e, n);
    }
  }
  static getPropertyDescriptor(e, i, s) {
    const { get: n, set: r } = Yt(this.prototype, e) ?? { get() {
      return this[i];
    }, set(a) {
      this[i] = a;
    } };
    return { get: n, set(a) {
      const o = n == null ? void 0 : n.call(this);
      r == null || r.call(this, a), this.requestUpdate(e, o, s);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? dt;
  }
  static _$Ei() {
    if (this.hasOwnProperty(ue("elementProperties"))) return;
    const e = ei(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(ue("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(ue("properties"))) {
      const i = this.properties, s = [...Xt(i), ...Qt(i)];
      for (const n of s) this.createProperty(n, i[n]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const i = litPropertyMetadata.get(e);
      if (i !== void 0) for (const [s, n] of i) this.elementProperties.set(s, n);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [i, s] of this.elementProperties) {
      const n = this._$Eu(i, s);
      n !== void 0 && this._$Eh.set(n, i);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const i = [];
    if (Array.isArray(e)) {
      const s = new Set(e.flat(1 / 0).reverse());
      for (const n of s) i.unshift(lt(n));
    } else e !== void 0 && i.push(lt(e));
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
    return Jt(e, this.constructor.elementStyles), e;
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
    var r;
    const s = this.constructor.elementProperties.get(e), n = this.constructor._$Eu(e, s);
    if (n !== void 0 && s.reflect === !0) {
      const a = (((r = s.converter) == null ? void 0 : r.toAttribute) !== void 0 ? s.converter : Oe).toAttribute(i, s.type);
      this._$Em = e, a == null ? this.removeAttribute(n) : this.setAttribute(n, a), this._$Em = null;
    }
  }
  _$AK(e, i) {
    var r, a;
    const s = this.constructor, n = s._$Eh.get(e);
    if (n !== void 0 && this._$Em !== n) {
      const o = s.getPropertyOptions(n), c = typeof o.converter == "function" ? { fromAttribute: o.converter } : ((r = o.converter) == null ? void 0 : r.fromAttribute) !== void 0 ? o.converter : Oe;
      this._$Em = n;
      const d = c.fromAttribute(i, o.type);
      this[n] = d ?? ((a = this._$Ej) == null ? void 0 : a.get(n)) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, i, s) {
    var n;
    if (e !== void 0) {
      const r = this.constructor, a = this[e];
      if (s ?? (s = r.getPropertyOptions(e)), !((s.hasChanged ?? Xe)(a, i) || s.useDefault && s.reflect && a === ((n = this._$Ej) == null ? void 0 : n.get(e)) && !this.hasAttribute(r._$Eu(e, s)))) return;
      this.C(e, i, s);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, i, { useDefault: s, reflect: n, wrapped: r }, a) {
    s && !(this._$Ej ?? (this._$Ej = /* @__PURE__ */ new Map())).has(e) && (this._$Ej.set(e, a ?? i ?? this[e]), r !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || s || (i = void 0), this._$AL.set(e, i)), n === !0 && this._$Em !== e && (this._$Eq ?? (this._$Eq = /* @__PURE__ */ new Set())).add(e));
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
        for (const [r, a] of this._$Ep) this[r] = a;
        this._$Ep = void 0;
      }
      const n = this.constructor.elementProperties;
      if (n.size > 0) for (const [r, a] of n) {
        const { wrapped: o } = a, c = this[r];
        o !== !0 || this._$AL.has(r) || c === void 0 || this.C(r, void 0, a, c);
      }
    }
    let e = !1;
    const i = this._$AL;
    try {
      e = this.shouldUpdate(i), e ? (this.willUpdate(i), (s = this._$EO) == null || s.forEach((n) => {
        var r;
        return (r = n.hostUpdate) == null ? void 0 : r.call(n);
      }), this.update(i)) : this._$EM();
    } catch (n) {
      throw e = !1, this._$EM(), n;
    }
    e && this._$AE(i);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    var i;
    (i = this._$EO) == null || i.forEach((s) => {
      var n;
      return (n = s.hostUpdated) == null ? void 0 : n.call(s);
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
const ge = globalThis, Me = ge.trustedTypes, ht = Me ? Me.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, Ct = "$lit$", F = `lit$${Math.random().toFixed(9).slice(2)}$`, Pt = "?" + F, ii = `<${Pt}>`, ee = document, me = () => ee.createComment(""), _e = (t) => t === null || typeof t != "object" && typeof t != "function", Qe = Array.isArray, si = (t) => Qe(t) || typeof (t == null ? void 0 : t[Symbol.iterator]) == "function", He = `[ 	
\f\r]`, pe = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, pt = /-->/g, ut = />/g, Z = RegExp(`>|${He}(?:([^\\s"'>=/]+)(${He}*=${He}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), gt = /'/g, vt = /"/g, zt = /^(?:script|style|textarea|title)$/i, Tt = (t) => (e, ...i) => ({ _$litType$: t, strings: e, values: i }), l = Tt(1), ni = Tt(2), le = Symbol.for("lit-noChange"), g = Symbol.for("lit-nothing"), mt = /* @__PURE__ */ new WeakMap(), Y = ee.createTreeWalker(ee, 129);
function Lt(t, e) {
  if (!Qe(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ht !== void 0 ? ht.createHTML(e) : e;
}
const ri = (t, e) => {
  const i = t.length - 1, s = [];
  let n, r = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = pe;
  for (let o = 0; o < i; o++) {
    const c = t[o];
    let d, p, h = -1, u = 0;
    for (; u < c.length && (a.lastIndex = u, p = a.exec(c), p !== null); ) u = a.lastIndex, a === pe ? p[1] === "!--" ? a = pt : p[1] !== void 0 ? a = ut : p[2] !== void 0 ? (zt.test(p[2]) && (n = RegExp("</" + p[2], "g")), a = Z) : p[3] !== void 0 && (a = Z) : a === Z ? p[0] === ">" ? (a = n ?? pe, h = -1) : p[1] === void 0 ? h = -2 : (h = a.lastIndex - p[2].length, d = p[1], a = p[3] === void 0 ? Z : p[3] === '"' ? vt : gt) : a === vt || a === gt ? a = Z : a === pt || a === ut ? a = pe : (a = Z, n = void 0);
    const m = a === Z && t[o + 1].startsWith("/>") ? " " : "";
    r += a === pe ? c + ii : h >= 0 ? (s.push(d), c.slice(0, h) + Ct + c.slice(h) + F + m) : c + F + (h === -2 ? o : m);
  }
  return [Lt(t, r + (t[i] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), s];
};
class fe {
  constructor({ strings: e, _$litType$: i }, s) {
    let n;
    this.parts = [];
    let r = 0, a = 0;
    const o = e.length - 1, c = this.parts, [d, p] = ri(e, i);
    if (this.el = fe.createElement(d, s), Y.currentNode = this.el.content, i === 2 || i === 3) {
      const h = this.el.content.firstChild;
      h.replaceWith(...h.childNodes);
    }
    for (; (n = Y.nextNode()) !== null && c.length < o; ) {
      if (n.nodeType === 1) {
        if (n.hasAttributes()) for (const h of n.getAttributeNames()) if (h.endsWith(Ct)) {
          const u = p[a++], m = n.getAttribute(h).split(F), _ = /([.?@])?(.*)/.exec(u);
          c.push({ type: 1, index: r, name: _[2], strings: m, ctor: _[1] === "." ? oi : _[1] === "?" ? li : _[1] === "@" ? ci : Ee }), n.removeAttribute(h);
        } else h.startsWith(F) && (c.push({ type: 6, index: r }), n.removeAttribute(h));
        if (zt.test(n.tagName)) {
          const h = n.textContent.split(F), u = h.length - 1;
          if (u > 0) {
            n.textContent = Me ? Me.emptyScript : "";
            for (let m = 0; m < u; m++) n.append(h[m], me()), Y.nextNode(), c.push({ type: 2, index: ++r });
            n.append(h[u], me());
          }
        }
      } else if (n.nodeType === 8) if (n.data === Pt) c.push({ type: 2, index: r });
      else {
        let h = -1;
        for (; (h = n.data.indexOf(F, h + 1)) !== -1; ) c.push({ type: 7, index: r }), h += F.length - 1;
      }
      r++;
    }
  }
  static createElement(e, i) {
    const s = ee.createElement("template");
    return s.innerHTML = e, s;
  }
}
function ce(t, e, i = t, s) {
  var a, o;
  if (e === le) return e;
  let n = s !== void 0 ? (a = i._$Co) == null ? void 0 : a[s] : i._$Cl;
  const r = _e(e) ? void 0 : e._$litDirective$;
  return (n == null ? void 0 : n.constructor) !== r && ((o = n == null ? void 0 : n._$AO) == null || o.call(n, !1), r === void 0 ? n = void 0 : (n = new r(t), n._$AT(t, i, s)), s !== void 0 ? (i._$Co ?? (i._$Co = []))[s] = n : i._$Cl = n), n !== void 0 && (e = ce(t, n._$AS(t, e.values), n, s)), e;
}
class ai {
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
    const { el: { content: i }, parts: s } = this._$AD, n = ((e == null ? void 0 : e.creationScope) ?? ee).importNode(i, !0);
    Y.currentNode = n;
    let r = Y.nextNode(), a = 0, o = 0, c = s[0];
    for (; c !== void 0; ) {
      if (a === c.index) {
        let d;
        c.type === 2 ? d = new xe(r, r.nextSibling, this, e) : c.type === 1 ? d = new c.ctor(r, c.name, c.strings, this, e) : c.type === 6 && (d = new di(r, this, e)), this._$AV.push(d), c = s[++o];
      }
      a !== (c == null ? void 0 : c.index) && (r = Y.nextNode(), a++);
    }
    return Y.currentNode = ee, n;
  }
  p(e) {
    let i = 0;
    for (const s of this._$AV) s !== void 0 && (s.strings !== void 0 ? (s._$AI(e, s, i), i += s.strings.length - 2) : s._$AI(e[i])), i++;
  }
}
class xe {
  get _$AU() {
    var e;
    return ((e = this._$AM) == null ? void 0 : e._$AU) ?? this._$Cv;
  }
  constructor(e, i, s, n) {
    this.type = 2, this._$AH = g, this._$AN = void 0, this._$AA = e, this._$AB = i, this._$AM = s, this.options = n, this._$Cv = (n == null ? void 0 : n.isConnected) ?? !0;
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
    e = ce(this, e, i), _e(e) ? e === g || e == null || e === "" ? (this._$AH !== g && this._$AR(), this._$AH = g) : e !== this._$AH && e !== le && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : si(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== g && _e(this._$AH) ? this._$AA.nextSibling.data = e : this.T(ee.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    var r;
    const { values: i, _$litType$: s } = e, n = typeof s == "number" ? this._$AC(e) : (s.el === void 0 && (s.el = fe.createElement(Lt(s.h, s.h[0]), this.options)), s);
    if (((r = this._$AH) == null ? void 0 : r._$AD) === n) this._$AH.p(i);
    else {
      const a = new ai(n, this), o = a.u(this.options);
      a.p(i), this.T(o), this._$AH = a;
    }
  }
  _$AC(e) {
    let i = mt.get(e.strings);
    return i === void 0 && mt.set(e.strings, i = new fe(e)), i;
  }
  k(e) {
    Qe(this._$AH) || (this._$AH = [], this._$AR());
    const i = this._$AH;
    let s, n = 0;
    for (const r of e) n === i.length ? i.push(s = new xe(this.O(me()), this.O(me()), this, this.options)) : s = i[n], s._$AI(r), n++;
    n < i.length && (this._$AR(s && s._$AB.nextSibling, n), i.length = n);
  }
  _$AR(e = this._$AA.nextSibling, i) {
    var s;
    for ((s = this._$AP) == null ? void 0 : s.call(this, !1, !0, i); e !== this._$AB; ) {
      const n = e.nextSibling;
      e.remove(), e = n;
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
  constructor(e, i, s, n, r) {
    this.type = 1, this._$AH = g, this._$AN = void 0, this.element = e, this.name = i, this._$AM = n, this.options = r, s.length > 2 || s[0] !== "" || s[1] !== "" ? (this._$AH = Array(s.length - 1).fill(new String()), this.strings = s) : this._$AH = g;
  }
  _$AI(e, i = this, s, n) {
    const r = this.strings;
    let a = !1;
    if (r === void 0) e = ce(this, e, i, 0), a = !_e(e) || e !== this._$AH && e !== le, a && (this._$AH = e);
    else {
      const o = e;
      let c, d;
      for (e = r[0], c = 0; c < r.length - 1; c++) d = ce(this, o[s + c], i, c), d === le && (d = this._$AH[c]), a || (a = !_e(d) || d !== this._$AH[c]), d === g ? e = g : e !== g && (e += (d ?? "") + r[c + 1]), this._$AH[c] = d;
    }
    a && !n && this.j(e);
  }
  j(e) {
    e === g ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class oi extends Ee {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === g ? void 0 : e;
  }
}
class li extends Ee {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== g);
  }
}
class ci extends Ee {
  constructor(e, i, s, n, r) {
    super(e, i, s, n, r), this.type = 5;
  }
  _$AI(e, i = this) {
    if ((e = ce(this, e, i, 0) ?? g) === le) return;
    const s = this._$AH, n = e === g && s !== g || e.capture !== s.capture || e.once !== s.once || e.passive !== s.passive, r = e !== g && (s === g || n);
    n && this.element.removeEventListener(this.name, this, s), r && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    var i;
    typeof this._$AH == "function" ? this._$AH.call(((i = this.options) == null ? void 0 : i.host) ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class di {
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
const Re = ge.litHtmlPolyfillSupport;
Re == null || Re(fe, xe), (ge.litHtmlVersions ?? (ge.litHtmlVersions = [])).push("3.3.1");
const hi = (t, e, i) => {
  const s = (i == null ? void 0 : i.renderBefore) ?? e;
  let n = s._$litPart$;
  if (n === void 0) {
    const r = (i == null ? void 0 : i.renderBefore) ?? null;
    s._$litPart$ = n = new xe(e.insertBefore(me(), r), r, void 0, i ?? {});
  }
  return n._$AI(t), n;
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const Q = globalThis;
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
V._$litElement$ = !0, V.finalized = !0, (Mt = Q.litElementHydrateSupport) == null || Mt.call(Q, { LitElement: V });
const je = Q.litElementPolyfillSupport;
je == null || je({ LitElement: V });
(Q.litElementVersions ?? (Q.litElementVersions = [])).push("4.2.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const se = (t) => (e, i) => {
  i !== void 0 ? i.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const pi = { attribute: !0, type: String, converter: Oe, reflect: !1, hasChanged: Xe }, ui = (t = pi, e, i) => {
  const { kind: s, metadata: n } = i;
  let r = globalThis.litPropertyMetadata.get(n);
  if (r === void 0 && globalThis.litPropertyMetadata.set(n, r = /* @__PURE__ */ new Map()), s === "setter" && ((t = Object.create(t)).wrapped = !0), r.set(i.name, t), s === "accessor") {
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
function k(t) {
  return (e, i) => typeof i == "object" ? ui(t, e, i) : ((s, n, r) => {
    const a = n.hasOwnProperty(r);
    return n.constructor.createProperty(r, s), a ? Object.getOwnPropertyDescriptor(n, r) : void 0;
  })(t, e, i);
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function f(t) {
  return k({ ...t, state: !0, attribute: !1 });
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const gi = (t, e, i) => (i.configurable = !0, i.enumerable = !0, Reflect.decorate && typeof e != "object" && Object.defineProperty(t, e, i), i);
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function vi(t, e) {
  return (i, s, n) => {
    const r = (a) => {
      var o;
      return ((o = a.renderRoot) == null ? void 0 : o.querySelector(t)) ?? null;
    };
    return gi(i, s, { get() {
      return r(this);
    } });
  };
}
class mi {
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
    entryId: n,
    overrides: r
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
      ...n ? { entry_id: n } : {},
      ...r && Object.keys(r).length ? { overrides: r } : {}
    });
  }
  callService(e, i, s) {
    return this.hass().callService(e, i, s);
  }
}
async function Fe(t, e, i) {
  const s = [...t], n = Array.from({ length: Math.min(e, s.length) }, async () => {
    for (; s.length; ) await i(s.shift());
  });
  await Promise.all(n);
}
const Ge = (t) => `data:image/png;base64,${t}`, _t = (t) => `data:${t.content_type};base64,${t.image}`;
class _i {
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
      this.set({ loading: !1, error: H(s) });
    }
  }
}
function H(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
function De(t) {
  return JSON.parse(JSON.stringify(t));
}
function X(t, e) {
  return t.widgets.find((i) => i.slot === e);
}
function Je(t, e, i) {
  const n = X(t, e) ? t.widgets.map((r) => r.slot === e ? { ...r, ...i, slot: e } : r) : [...t.widgets, { type: "", ...i, slot: e }];
  return { ...t, widgets: n };
}
function fi(t, e, i, s = {}) {
  const n = X(t, e), r = { slot: e, type: i, options: { ...s } };
  n != null && n.entity_id && (r.entity_id = n.entity_id), n != null && n.label && (r.label = n.label), n != null && n.color && (r.color = n.color);
  const a = n ? t.widgets.map((o) => o.slot === e ? r : o) : [...t.widgets, r];
  return { ...t, widgets: a };
}
function bi(t, e, i, s) {
  const n = X(t, e), r = { ...(n == null ? void 0 : n.options) ?? {} };
  return s === void 0 ? delete r[i] : r[i] = s, Je(t, e, { options: r });
}
function yi(t, e, i) {
  if (e === i) return t;
  const s = t.widgets.map(
    (n) => n.slot === e ? { ...n, slot: i } : n.slot === i ? { ...n, slot: e } : n
  );
  return { ...t, widgets: s };
}
function $i(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot !== e) };
}
function xi(t, e) {
  return t.widgets.filter((i) => i.slot >= e && i.type);
}
function wi(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot < e) };
}
function ki(t, e) {
  return t.widgets.filter((i) => i.type && i.slot < e).length;
}
function B(t, e, i = `${e}s`) {
  return `${t} ${t === 1 ? e : i}`;
}
function ft(t) {
  return `${Math.ceil(t / 1024)} KB`;
}
function Ke(t, e) {
  var i;
  return ((i = t == null ? void 0 : t.layout_types[e]) == null ? void 0 : i.slots) ?? 4;
}
function Si(t, e) {
  var a, o;
  const i = e.layout === "custom" ? "Custom" : ((a = t == null ? void 0 : t.layout_types[e.layout]) == null ? void 0 : a.name) ?? e.layout, s = (t == null ? void 0 : t.themes[e.theme]) ?? e.theme, n = e.layout === "custom" && ((o = e.custom_slots) != null && o.length) ? e.custom_slots.length : Ke(t, e.layout), r = ki(e, n);
  return `${i} · ${s} · ${B(r, "widget")}`;
}
function Di(t, e, i) {
  return t.label ? t.label : t.entity_id ? e(t.entity_id) ?? t.entity_id : i;
}
function Ai(t) {
  const e = [5, 10, 15, 30, 60, 120, 300];
  return (e.includes(t) || t <= 0 ? e : [...e, t].sort((s, n) => s - n)).map((s) => ({ value: s, label: Nt(s) }));
}
function Nt(t) {
  return t < 60 ? `${t} s` : t % 60 === 0 ? `${t / 60} min` : `${Math.floor(t / 60)} min ${t % 60} s`;
}
function Oi(t, e) {
  if (!t) return null;
  const i = t.includes("?") ? "&" : "?";
  return e ? `${t}${i}v=${encodeURIComponent(e)}` : t;
}
function Mi(t, e = "New view") {
  const i = new Set(t.map((n) => n.name));
  if (!i.has(e)) return e;
  let s = 2;
  for (; i.has(`${e} ${s}`); ) s += 1;
  return `${e} ${s}`;
}
const Ce = J`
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
`, bt = {
  values: "#0a84ff",
  home: "#30a14e",
  time: "#ff9f0a",
  history: "#8e5cf6",
  pictures: "#e0436b",
  custom: "#5f6b7a"
}, Ei = {
  values: "Values",
  home: "Home",
  time: "Time & weather",
  history: "History",
  pictures: "Pictures",
  custom: "Custom"
}, P = {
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
function Ci(t, e = 1500) {
  const s = 6e4 - t % 6e4 + e;
  return s > 6e4 ? s - 6e4 : s;
}
function Ht(t, e = 1500) {
  let i;
  const s = () => {
    i = setTimeout(() => {
      s(), t();
    }, Ci(Date.now(), e));
  };
  return s(), () => clearTimeout(i);
}
const yt = "Settings → Devices & services";
function Rt(t) {
  const e = t.state ?? "loaded";
  return e === "loaded" ? t.online ? { kind: "online", live: !0, label: "Online" } : { kind: "offline", live: !0, label: "Offline" } : t.disabled ? {
    kind: "disabled",
    live: !1,
    label: "Disabled",
    title: "This display is disabled",
    hint: `Enable it in ${yt} to show your views on it again.`,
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
    hint: `Check the Home Assistant logs, then reload it from ${yt}.`,
    alert: "error"
  };
}
function Pi(t) {
  return t.some((e) => {
    const i = Rt(e).kind;
    return i === "retrying" || i === "starting";
  });
}
function be(t, e, i) {
  const s = e + i;
  if (e < 0 || e >= t.length || s < 0 || s >= t.length)
    return t;
  const n = [...t], [r] = n.splice(e, 1);
  return n.splice(s, 0, r), n;
}
function zi(t, e, i) {
  return be(t, e, i - e);
}
function Ti(t, e) {
  return [...t, ...e.filter((i) => !t.includes(i))];
}
function Li(t, e) {
  return t.filter((i) => i !== e);
}
function jt(t, e = []) {
  return t.filter((i) => !e.includes(i));
}
function $t(t, e, i, s = []) {
  const n = jt(t, s), r = e ? t.indexOf(e) : -1;
  if (r < 0) {
    const a = n.length ? n : t;
    return a.length ? a[i === 1 ? 0 : a.length - 1] : null;
  }
  for (let a = 1; a < t.length; a++) {
    const o = t[(r + i * a + t.length * a) % t.length];
    if (!s.includes(o)) return o;
  }
  return e;
}
function et(t, e) {
  if (t.value !== void 0 && t.value !== null)
    return t.value;
  if (t.index !== void 0 && t.index !== null)
    return e[t.index];
}
var Ni = Object.defineProperty, Hi = Object.getOwnPropertyDescriptor, Pe = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? Hi(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && Ni(e, i, n), n;
};
let de = class extends V {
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
de.styles = J`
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
Pe([
  k()
], de.prototype, "heading", 2);
Pe([
  k({ type: Boolean, reflect: !0 })
], de.prototype, "open", 2);
Pe([
  vi("dialog")
], de.prototype, "_dialog", 2);
de = Pe([
  se("gm-dialog")
], de);
const Ri = 8;
function ji(t, e, i, s = Ri) {
  const n = Math.max(s, i.width - t.right), r = Math.max(0, i.height - t.bottom - s), a = Math.max(0, t.top - s);
  return e <= r || r >= a ? { top: t.bottom, right: n, maxHeight: r } : { bottom: i.height - t.top, right: n, maxHeight: a };
}
var Ii = Object.defineProperty, Ui = Object.getOwnPropertyDescriptor, we = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? Ui(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && Ii(e, i, n), n;
};
let te = class extends V {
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
        this._at = ji(this.getBoundingClientRect(), i.scrollHeight, s);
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
        .path=${P.dots}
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
te.styles = J`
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
we([
  k({ attribute: !1 })
], te.prototype, "items", 2);
we([
  k()
], te.prototype, "label", 2);
we([
  f()
], te.prototype, "_open", 2);
we([
  f()
], te.prototype, "_at", 2);
te = we([
  se("gm-menu")
], te);
var Vi = Object.defineProperty, Bi = Object.getOwnPropertyDescriptor, ne = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? Bi(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && Vi(e, i, n), n;
};
let q = class extends V {
  constructor() {
    super(...arguments), this.src = null, this.alt = "", this.size = 240, this.imgClass = "", this.busy = !1, this.dim = !1;
  }
  render() {
    const t = this.size >= 480;
    return l`
      <div class="bezel" style="--size: ${this.size}px">
        <div class="screen">
          ${this.src ? l`<img
                class=${this.imgClass}
                src=${this.src}
                alt=${this.alt}
                draggable="false"
                style=${t ? "image-rendering: pixelated" : ""}
              />` : l`<div class="empty"><slot name="empty"></slot></div>`}
          <div class="overlay"><slot></slot></div>
          ${this.busy ? l`<div class="progress"></div>` : g}
        </div>
      </div>
    `;
  }
};
q.styles = J`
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
ne([
  k()
], q.prototype, "src", 2);
ne([
  k()
], q.prototype, "alt", 2);
ne([
  k({ type: Number })
], q.prototype, "size", 2);
ne([
  k({ attribute: "img-class" })
], q.prototype, "imgClass", 2);
ne([
  k({ type: Boolean, reflect: !0 })
], q.prototype, "busy", 2);
ne([
  k({ type: Boolean, reflect: !0 })
], q.prototype, "dim", 2);
q = ne([
  se("gm-screen")
], q);
var qi = Object.defineProperty, Wi = Object.getOwnPropertyDescriptor, R = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? Wi(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && qi(e, i, n), n;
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
    } catch (n) {
      this._notify(`Couldn't ${s}: ${H(n)}`);
    }
    this._changed();
  }
  // ---- actions -------------------------------------------------------------------
  async _show(t) {
    if (t) {
      try {
        await this.api.showView(this.device.entry_id, t);
      } catch (e) {
        this._notify(`Couldn't show that view: ${H(e)}`);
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
      this._rotation = i, this._notify(`Couldn't ${e}: ${H(s)}`);
    }
    this._changed();
  }
  async _setCycling(t, e) {
    const i = this._skipped;
    this._skipped = e ? i.filter((s) => s !== t) : [...i, t];
    try {
      this._skipped = (await this.api.setViewCycling(this.device.entry_id, t, e)).skipped_views;
    } catch (s) {
      this._skipped = i, this._notify(`Couldn't ${e ? "include" : "skip"} the view: ${H(s)}`);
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
        this._setRotation(be(this._rotation, e, -1), "reorder the rotation");
        break;
      case "later":
        this._setRotation(be(this._rotation, e, 1), "reorder the rotation");
        break;
      case "remove":
        this._setRotation(Li(this._rotation, t), "remove the view");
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
    const t = this.device, e = Rt(t), i = this._state("preview"), s = this._state("active"), n = (s == null ? void 0 : s.state) === "off", r = t.display_mode === "builtin", a = i && i.state !== "unavailable" ? Oi(i.attributes.entity_picture, i.state) : null, o = a && this.hass.hassUrl ? this.hass.hassUrl(a) : a, c = this.views.find((d) => d.id === t.current_view_id);
    return l`
      <ha-card outlined>
        <div class="top ${this.narrow ? "narrow" : ""}">
          <gm-screen
            .src=${o}
            .size=${this.narrow ? 200 : 184}
            alt="${t.name}'s screen"
            ?dim=${!t.online || n}
          >
            <div slot="empty" class="screen-empty">
              ${t.online ? l`<ha-spinner size="s"></ha-spinner><span>Waiting for the first frame</span>` : l`<ha-icon icon=${e.kind === "disabled" ? "mdi:monitor-off" : "mdi:lan-disconnect"}></ha-icon
                    ><span>${e.label}</span>`}
            </div>
            ${n ? l`<div class="screen-badge"><ha-icon icon="mdi:pause"></ha-icon></div>` : g}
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

            ${e.live ? t.online ? n ? l`<div class="now">
                    <span class="now-label">Paused</span>
                    <ha-button size="s" appearance="filled" @click=${() => this._service("switch", "turn_on", { entity_id: s.entity_id }, "resume")}>Resume</ha-button>
                  </div>` : r ? l`<div class="now">
                      <ha-icon icon="mdi:television-classic"></ha-icon>
                      <span class="now-label">Built-in: <strong>${t.builtin_mode ?? "firmware screen"}</strong></span>
                      ${this._rotation.length ? l`<ha-button size="s" appearance="filled" @click=${() => this._show(jt(this._rotation, this._skipped)[0] ?? this._rotation[0])}>Show my views</ha-button>` : g}
                    </div>` : l`<div class="now">
                      <span class="now-label">Now showing</span>
                      <strong class="ellipsis now-view">${(c == null ? void 0 : c.name) ?? (this._rotation.length ? "—" : "Welcome screen")}</strong>
                      ${this._rotation.length > 1 ? l`<span class="stepper">
                            <ha-icon-button .path=${P.prev} label="Previous view" @click=${() => this._show($t(this._rotation, t.current_view_id ?? null, -1, this._skipped))}></ha-icon-button>
                            <ha-icon-button .path=${P.next} label="Next view" @click=${() => this._show($t(this._rotation, t.current_view_id ?? null, 1, this._skipped))}></ha-icon-button>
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
    const e = this._state("brightness"), i = this._state("view_cycling"), s = this._state("cycle_interval"), n = this._brightness ?? Number((e == null ? void 0 : e.state) ?? NaN), r = Number((s == null ? void 0 : s.state) ?? NaN), a = Ai(Number.isFinite(r) ? r : 30);
    return l`<div class="controls">
      ${e && Number.isFinite(n) ? l`<div class="control">
            <ha-icon icon="mdi:brightness-6" title="Brightness"></ha-icon>
            <ha-slider
              class="grow"
              min="0"
              max="100"
              step="1"
              .value=${n}
              ?disabled=${t}
              aria-label="Brightness"
              @input=${(o) => this._brightness = Number(o.target.value)}
              @change=${async (o) => {
      const c = Number(o.target.value);
      await this._service("number", "set_value", { entity_id: e.entity_id, value: c }, "set the brightness"), this._brightness = null;
    }}
            ></ha-slider>
            <span class="value">${Math.round(n)}%</span>
          </div>` : g}
      ${i && this._rotation.length > 1 ? l`<div class="control">
            <ha-icon icon="mdi:rotate-right" title="Rotate views"></ha-icon>
            <label class="grow switch-label" for="cycle-${this.device.entry_id}">Rotate views</label>
            ${i.state === "on" && s && Number.isFinite(r) ? l`<ha-select
                  class="interval"
                  label="Every"
                  .value=${String(r)}
                  .options=${a.map((o) => ({ value: String(o.value), label: o.label }))}
                  ?disabled=${t}
                  @selected=${(o) => {
      const c = et(o.detail, a.map((d) => String(d.value)));
      c && Number(c) !== r && this._service("number", "set_value", { entity_id: s.entity_id, value: Number(c) }, "change the interval");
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
    const e = new Map(this.views.map((d) => [d.id, d])), i = this._rotation.filter((d) => e.has(d)), s = ((o = this._state("view_cycling")) == null ? void 0 : o.state) === "on", n = this.views.filter((d) => !this._rotation.includes(d.id)), r = this.device.display_mode === "builtin" ? null : this.device.current_view_id, a = i.filter((d) => this._skipped.includes(d)).length;
    return l`<div class="rotation">
      <div class="rotation-head">
        <span class="caption">Rotation</span>
        <span class="muted">${B(i.length, "view")}${a ? ` · ${a} skipped` : ""}</span>
        ${t ? i.length > 1 && !s ? l`<span class="muted hint">Rotation is off: tap a view to show it.</span>` : i.length > 1 ? l`<span class="muted hint">Every ${Nt(Number(((c = this._state("cycle_interval")) == null ? void 0 : c.state) ?? 0))}</span>` : g : l`<span class="muted hint">Changes apply once the display is back.</span>`}
      </div>
      <div class="strip-row">
        <ha-sortable
          draggable-selector=".thumb"
          .disabled=${this.narrow}
          @item-moved=${(d) => {
      d.stopPropagation(), this._setRotation(zi(i, d.detail.oldIndex, d.detail.newIndex), "reorder the rotation");
    }}
        >
          <div class="strip" role="list">
            ${i.map((d, p) => {
      var A, M;
      const h = e.get(d), u = d === r, m = this._skipped.includes(d), _ = Object.keys(((A = this.device.view_overrides) == null ? void 0 : A[d]) ?? {}).length, y = m ? `${h.name} (skipped when cycling)` : h.name;
      return l`<div class="thumb ${u ? "current" : ""} ${m ? "skipped" : ""}" role="listitem" data-view-id=${d}>
                <button
                  class="reset thumb-button focus-ring"
                  aria-current=${u ? "true" : "false"}
                  aria-label=${t ? `Show ${y} now` : y}
                  title=${u ? `${y} (on screen)` : t ? `Show ${y} now` : y}
                  aria-disabled=${t ? "false" : "true"}
                  @click=${() => t && this._show(d)}
                >
                  ${this.thumbs.get(d) ? l`<img src=${this.thumbs.get(d)} alt="" draggable="false" />` : l`<span class="skeleton"></span>`}
                  <span class="thumb-name ellipsis">${h.name}</span>
                </button>
                ${m ? l`<span class="skip-badge" title="Skipped when cycling"><ha-icon icon="mdi:debug-step-over"></ha-icon></span>` : g}
                ${_ ? l`<span class="override-badge" title="Customized for ${this.device.name} (${B(_, "slot")})"><ha-icon icon="mdi:tune-variant"></ha-icon></span>` : g}
                <gm-menu
                  class="thumb-menu"
                  label="${h.name} actions"
                  .items=${[
        { key: "show", label: "Show now", icon: "mdi:monitor-eye", disabled: u || !t },
        { key: "edit", label: "Edit view", icon: "mdi:pencil" },
        {
          key: "customize",
          label: "Customize for this display",
          icon: "mdi:tune-variant",
          disabled: !((M = h.widgets) != null && M.length)
        },
        { key: "earlier", label: "Move earlier", icon: "mdi:arrow-left", disabled: p === 0 },
        { key: "later", label: "Move later", icon: "mdi:arrow-right", disabled: p === i.length - 1 },
        m ? { key: "cycle", label: "Include when cycling", icon: "mdi:sync" } : { key: "skip", label: "Skip when cycling", icon: "mdi:debug-step-over" },
        { key: "remove", label: "Remove from this display", icon: "mdi:playlist-remove", danger: !0 }
      ]}
                  @action=${(w) => this._thumbAction(d, this._rotation.indexOf(d), w.detail)}
                ></gm-menu>
              </div>`;
    })}
          </div>
        </ha-sortable>
        ${n.length || !i.length ? l`<button
              class="reset add-thumb focus-ring ${i.length ? "" : "wide"}"
              @click=${() => {
      this._adding = /* @__PURE__ */ new Set(), this._addOpen = !0;
    }}
              ?disabled=${!n.length}
            >
              <ha-svg-icon .path=${P.plus}></ha-svg-icon>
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
      this._setRotation(Ti(this._rotation, i), "add the views");
    }}
        >Add ${this._adding.size ? B(this._adding.size, "view") : ""}</ha-button
      >
    </gm-dialog>`;
  }
};
T.styles = [
  Ce,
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
R([
  k({ attribute: !1 })
], T.prototype, "hass", 2);
R([
  k({ attribute: !1 })
], T.prototype, "api", 2);
R([
  k({ attribute: !1 })
], T.prototype, "device", 2);
R([
  k({ attribute: !1 })
], T.prototype, "views", 2);
R([
  k({ attribute: !1 })
], T.prototype, "thumbs", 2);
R([
  k({ type: Boolean })
], T.prototype, "narrow", 2);
R([
  f()
], T.prototype, "_rotation", 2);
R([
  f()
], T.prototype, "_skipped", 2);
R([
  f()
], T.prototype, "_addOpen", 2);
R([
  f()
], T.prototype, "_adding", 2);
R([
  f()
], T.prototype, "_brightness", 2);
T = R([
  se("gm-device-card")
], T);
function Fi(t, e, i) {
  return t.filter((s) => s.assigned_views.includes(e)).filter((s) => {
    var r, a;
    const n = (r = s.entities) == null ? void 0 : r.animations;
    return n !== void 0 && ((a = i[n]) == null ? void 0 : a.state) === "off";
  }).map((s) => s.name);
}
function Gi(t, e) {
  return t ? "Rendering the animation…" : e ? "Playing the animation." : "";
}
const Ji = (t) => JSON.stringify([t.layout, t.theme, t.widgets, t.custom_slots ?? null]), Ki = (t) => t.animated || t.too_large;
class Zi {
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
class Yi {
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
    const s = this.opts.key(i), n = this.opts.cache.get(s);
    if (n !== void 0) {
      this.set({ result: n, loading: !1, error: null });
      return;
    }
    if (this.inFlight) {
      this.wanted = !0;
      return;
    }
    this.inFlight = !0, this.set({ loading: !0, error: null }), this.opts.fetch(i).then(
      (r) => {
        this.opts.keep(r) && this.opts.cache.set(s, r), this.settle(s, { result: r });
      },
      (r) => this.settle(s, { error: H(r) })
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
const Xi = /* @__PURE__ */ new Set(["empty", "html_empty", "unknown_option"]), oe = (t) => `“${String(t)}”`;
function xt(t) {
  return t.charAt(0).toUpperCase() + t.slice(1);
}
function Ie(t) {
  return (t.texts ?? []).map((i, s) => {
    var r;
    const n = (r = t.px) == null ? void 0 : r[s];
    return n ? `${oe(i)} (${n}px over)` : oe(i);
  }).join(", ");
}
function Ue(t, e) {
  var s;
  const i = t.option ?? "";
  return ((s = e == null ? void 0 : e.options.find((n) => n.key === i)) == null ? void 0 : s.label) ?? i;
}
function Qi(t, e) {
  return t == null ? `above the maximum (${e})` : e == null ? `below the minimum (${t})` : `outside ${t} to ${e}`;
}
function es(t, e = {}) {
  if (Xi.has(t.kind)) return null;
  const { schema: i } = e, s = (r = "") => {
    var a;
    return ((a = e.entityName) == null ? void 0 : a.call(e, r)) ?? r;
  }, n = (r) => ({ severity: "warning", text: r });
  switch (t.kind) {
    case "text_overflow":
      return n(`Text runs off the side of the cell: ${Ie(t)}`);
    case "text_cut":
      return n(`Text is cut off at the top or bottom of the cell: ${Ie(t)}`);
    case "text_ellipsis":
      return n(
        `Text doesn't fit even at the smallest size, so the display cuts it short: ${Ie(t)}`
      );
    case "template_names":
      return n(
        `The template uses names that don't exist here: ${(t.names ?? []).join(", ")}. Home Assistant's own template extensions aren't available in HTML widgets.`
      );
    case "keyframes_still":
      return n("The template has @keyframes, but Animate is off: the display shows a still.");
    case "entity_missing":
      return n(`${t.entity_id} doesn't exist.`);
    case "entity_unavailable":
      return { severity: "info", text: `${s(t.entity_id)} is ${t.state}.` };
    case "not_numeric":
      return n(
        `${(i == null ? void 0 : i.name) ?? xt(t.widget ?? "This widget")} needs a number, but ${s(t.entity_id)} is ${oe(t.state)}.`
      );
    case "option_value":
      return n(`${Ue(t, i)}: ${oe(t.value)} isn't one of its choices.`);
    case "option_not_number":
      return n(`${Ue(t, i)}: ${oe(t.value)} isn't a number.`);
    case "option_out_of_range":
      return n(
        `${Ue(t, i)}: ${t.value} is ${Qi(t.min, t.max)}.`
      );
    case "unknown_type":
      return t.type ? n(`There is no ${oe(t.type)} widget: the display leaves this cell empty.`) : null;
    case "invalid_options":
      return n("This widget's settings can't be read: the cell shows an error.");
    default:
      return n(`${xt(t.message)}${/[.!?]$/.test(t.message) ? "" : "."}`);
  }
}
function ts(t, e = () => ({})) {
  const i = /* @__PURE__ */ new Map();
  for (const s of t ?? []) {
    const n = es(s, e(s.slot));
    if (!n) continue;
    const r = i.get(s.slot) ?? [];
    r.some((a) => a.text === n.text) || r.push(n), i.set(s.slot, r);
  }
  for (const s of i.values())
    s.sort((n, r) => +(n.severity === "info") - +(r.severity === "info"));
  return i;
}
function is(t) {
  return t != null && t.length ? t.some((e) => e.severity === "warning") ? "warning" : "info" : null;
}
const ye = 70, $e = 64, ve = 12, N = 0.015, x = (t) => Math.round(t * 1e4) / 1e4, ss = 0.05;
function wt(t) {
  const e = [...new Set(t)].sort((n, r) => n - r), i = /* @__PURE__ */ new Map();
  let s = 0;
  for (; s < e.length; ) {
    let n = s;
    for (; n + 1 < e.length && e[n + 1] - e[s] <= ss; ) n++;
    const r = e.slice(s, n + 1), a = r[0], o = r[r.length - 1];
    let c = (a + o) / 2;
    a <= 0.02 ? c = 0 : o >= 0.98 && (c = 1), c = x(c);
    for (const d of r) i.set(d, c);
    s = n + 1;
  }
  return i;
}
function ns(t) {
  if (!t.length) return [[0, 0, 1, 1]];
  const e = Math.min(...t.map(([p]) => p)), i = Math.min(...t.map(([, p]) => p)), s = Math.max(...t.map(([p, , h]) => p + h)), n = Math.max(...t.map(([, p, , h]) => p + h)), r = s - e || 1, a = n - i || 1, o = t.map(([p, h, u, m]) => {
    const _ = x((p - e) / r), y = x((h - i) / a), A = x((p + u - e) / r), M = x((h + m - i) / a);
    return [_, y, A, M];
  }), c = wt(o.flatMap(([p, , h]) => [p, h])), d = wt(o.flatMap(([, p, , h]) => [p, h]));
  return o.map(([p, h, u, m]) => {
    const _ = c.get(p) ?? p, y = d.get(h) ?? h, A = c.get(u) ?? u, M = d.get(m) ?? m;
    return [_, y, x(Math.max(0.01, A - _)), x(Math.max(0.01, M - y))];
  });
}
function Ve(t, e, i, s = 2) {
  const n = t[e];
  return !n || t.length + (s - 1) > ve ? !1 : n[2] * i / s >= ye;
}
function Be(t, e, i, s = 2) {
  const n = t[e];
  return !n || t.length + (s - 1) > ve ? !1 : n[3] * i / s >= $e;
}
function rs(t, e, i, s, n = 2) {
  const r = e[i];
  if (!r) return t;
  const [a, o, c, d] = r, p = [];
  for (let _ = 0; _ < n; _++)
    if (s === "h") {
      const y = x(a + c * _ / n), A = _ === n - 1 ? x(a + c) : x(a + c * (_ + 1) / n);
      p.push([y, o, x(A - y), d]);
    } else {
      const y = x(o + d * _ / n), A = _ === n - 1 ? x(o + d) : x(o + d * (_ + 1) / n);
      p.push([a, y, c, x(A - y)]);
    }
  const h = n - 1, u = [...e.slice(0, i), ...p, ...e.slice(i + 1)], m = t.widgets.map(
    (_) => _.slot > i ? { ..._, slot: _.slot + h } : _
  );
  return {
    ...t,
    layout: "custom",
    custom_slots: u,
    widgets: m
  };
}
const as = (t, e) => e === "v" ? t[0] : t[1], tt = (t, e) => e === "v" ? t[0] + t[2] : t[1] + t[3], It = (t, e) => e === "v" ? [t[1], t[1] + t[3]] : [t[0], t[0] + t[2]];
function os(t, e) {
  const i = t.map((n) => tt(n, e)).filter((n) => n < 1 - N).sort((n, r) => n - r), s = [];
  for (const n of i) {
    const r = s[s.length - 1];
    r && n - r[r.length - 1] <= N ? r.push(n) : s.push([n]);
  }
  return s.map(
    (n) => x(n.reduce((r, a) => r + a, 0) / n.length)
  );
}
function ls(t, e, i) {
  const s = t.map((r, a) => {
    const [o, c] = It(r, e);
    return { idx: a, from: o, to: c };
  }).filter(({ idx: r }) => {
    const a = t[r];
    return Math.abs(tt(a, e) - i) < N || Math.abs(as(a, e) - i) < N;
  }).sort((r, a) => r.from - a.from || r.idx - a.idx), n = [];
  for (const r of s) {
    const a = n[n.length - 1], o = a ? Math.max(...a.map((c) => c.to)) : -1 / 0;
    a && r.from <= o + N ? a.push(r) : n.push([r]);
  }
  return n.map((r) => r.map((a) => a.idx).sort((a, o) => a - o));
}
function kt(t, e = "aligned") {
  if (e === "cell") {
    const s = [];
    for (let n = 0; n < t.length; n++) {
      const [r, a, o, c] = t[n];
      for (let d = 0; d < t.length; d++) {
        if (n === d) continue;
        const [p, h, u, m] = t[d], _ = Math.abs(a - h) < N && Math.abs(c - m) < N, y = Math.abs(r - p) < N && Math.abs(o - u) < N;
        _ && Math.abs(r + o - p) < N ? s.push({ axis: "v", pos: x(r + o), before: [n], after: [d], span: [a, x(a + c)] }) : y && Math.abs(a + c - h) < N && s.push({ axis: "h", pos: x(a + c), before: [n], after: [d], span: [r, x(r + o)] });
      }
    }
    return s;
  }
  const i = (s) => {
    const n = [];
    for (const r of os(t, s))
      for (const a of ls(t, s, r)) {
        const o = [], c = [];
        for (const p of a)
          Math.abs(tt(t[p], s) - r) < N ? o.push(p) : c.push(p);
        if (!o.length || !c.length) continue;
        const d = a.map((p) => It(t[p], s));
        n.push({
          axis: s,
          pos: r,
          before: o,
          after: c,
          span: [
            x(Math.min(...d.map(([p]) => p))),
            x(Math.max(...d.map(([, p]) => p)))
          ]
        });
      }
    return n;
  };
  return [...i("v"), ...i("h")];
}
function cs(t, e, i, s, n, r) {
  const a = i.axis === "v" ? ye / n : $e / r;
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
  const d = Math.round(s * 20) / 20, p = x(Math.max(o, Math.min(c, d))), h = e.map((u) => [...u]);
  for (const u of i.before)
    i.axis === "v" ? h[u][2] = x(p - h[u][0]) : h[u][3] = x(p - h[u][1]);
  for (const u of i.after)
    if (i.axis === "v") {
      const m = h[u][0] + h[u][2];
      h[u][0] = p, h[u][2] = x(m - p);
    } else {
      const m = h[u][1] + h[u][3];
      h[u][1] = p, h[u][3] = x(m - p);
    }
  return {
    view: {
      ...t,
      layout: "custom",
      custom_slots: h
    },
    pos: p
  };
}
function ds(t, e, i, s) {
  const n = e[i], r = e[s];
  if (!n || !r || i === s) return { view: t, selectedSlot: i };
  const a = Math.min(i, s), o = Math.max(i, s), c = x(Math.min(n[0], r[0])), d = x(Math.min(n[1], r[1])), p = x(Math.max(n[0] + n[2], r[0] + r[2])), h = x(Math.max(n[1] + n[3], r[1] + r[3])), u = [c, d, x(p - c), x(h - d)], m = e.map((w, W) => W === a ? u : w).filter((w, W) => W !== o), _ = t.widgets.find((w) => w.slot === i && w.type), y = t.widgets.find((w) => w.slot === s && w.type), A = _ ?? y, M = t.widgets.filter((w) => w.slot !== i && w.slot !== s).map((w) => w.slot > o ? { ...w, slot: w.slot - 1 } : w);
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
function hs(t, e, i) {
  return e.filter((s) => s.assigned_views.includes(i)).filter((s) => {
    const n = s.width ?? 240, r = s.height ?? 240;
    return t.some(([, , a, o]) => a * n < ye || o * r < $e);
  }).map((s) => s.name);
}
const ps = {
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
}, us = {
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
}, Ut = {
  sizes: ps,
  samples: us
}, Vt = Ut.sizes, gs = Ut.samples;
function St(t, e) {
  return [t < 100, e < 100, Math.min(t, e) < 130];
}
function Bt(t, e) {
  const i = St(t, e);
  let s = "", n = 1 / 0;
  for (const [r, [a, o]] of Object.entries(Vt)) {
    const d = St(a, o).filter((p, h) => p !== i[h]).length * 10 + Math.abs(Math.log(t / a)) + Math.abs(Math.log(e / o));
    d < n && (s = r, n = d);
  }
  return s;
}
function vs(t, e, i, s, n) {
  const r = gs[i];
  return !r || !(s > 0) || !(n > 0) ? null : `${t}/${r}_${Bt(s, n)}.png?v=${encodeURIComponent(e)}`;
}
function ms(t) {
  return Vt[t];
}
function _s(t) {
  if (!t || t.length !== 3) return "#000000";
  const [e, i, s] = t;
  return `#${[e, i, s].map((n) => Math.max(0, Math.min(255, n)).toString(16).padStart(2, "0")).join("")}`;
}
function Dt(t) {
  const e = t.trim();
  if (!e) return null;
  const i = e.match(/^#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/);
  if (i) {
    let r = i[1];
    return r.length === 3 && (r = r[0] + r[0] + r[1] + r[1] + r[2] + r[2]), [
      parseInt(r.slice(0, 2), 16),
      parseInt(r.slice(2, 4), 16),
      parseInt(r.slice(4, 6), 16)
    ];
  }
  const s = e.match(/^(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})$/);
  if (s) {
    const r = Math.min(255, parseInt(s[1], 10)), a = Math.min(255, parseInt(s[2], 10)), o = Math.min(255, parseInt(s[3], 10));
    return [r, a, o];
  }
  const n = e.match(
    /^rgb\s*\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i
  );
  if (n) {
    const r = Math.min(255, parseInt(n[1], 10)), a = Math.min(255, parseInt(n[2], 10)), o = Math.min(255, parseInt(n[3], 10));
    return [r, a, o];
  }
  return null;
}
const fs = () => ({ value: 0, color: [255, 255, 0] }), bs = () => ({ entity_id: "", target: 100 }), ys = () => ({ entity_id: "" });
function $s(t, e, i) {
  const s = t.visible_when;
  return s ? Object.entries(s).every(([n, r]) => {
    const a = e.find((c) => c.key === n);
    if (!a) return !0;
    const o = (i == null ? void 0 : i[n]) ?? a.default;
    return r.some((c) => c === o);
  }) : !0;
}
function xs(t, e) {
  return t.filter((i) => $s(i, t, e));
}
var ws = Object.defineProperty, ks = Object.getOwnPropertyDescriptor, ke = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? ks(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && ws(e, i, n), n;
};
const Ss = (() => {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC", "Europe/London", "Europe/Paris", "America/New_York", "Asia/Tokyo"];
  }
})(), At = (t) => Array.isArray(t) && t.length === 3 && t.every((e) => typeof e == "number");
let ie = class extends V {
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
    const t = xs(this.schema.options ?? [], this.widget.options), e = t.filter((s) => s.type === "boolean"), i = t.filter((s) => s.type !== "boolean");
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
    const n = i.map((r) => r.value);
    return l`<ha-select
      .label=${t}
      .value=${e}
      .options=${i}
      @selected=${(r) => {
      const a = et(r.detail, n);
      a !== void 0 && a !== e && s(a);
    }}
      @closed=${(r) => r.stopPropagation()}
    >
      ${i.map((r) => l`<mwc-list-item value=${r.value}>${r.label}</mwc-list-item>`)}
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
          ...Ss.map((s) => ({ value: s, label: s }))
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
    const n = e ? _s(e) : "", r = (a) => {
      const o = Dt(a.target.value);
      o && i(o);
    };
    return l`<div class="color">
      <label class="swatch ${n ? "" : "unset"}" style=${n ? `background:${n}` : ""} title="Pick a colour">
        <input type="color" .value=${n || "#ffffff"} @input=${r} aria-label="${t} colour" />
      </label>
      <ha-input
        class="grow"
        .label=${t}
        .value=${n}
        placeholder="Theme default"
        @change=${(a) => {
      const o = a.target.value.trim();
      if (!o) return s ? i(void 0) : void 0;
      const c = Dt(o);
      c && i(c);
    }}
      ></ha-input>
      ${s && n ? l`<ha-icon-button .path=${P.close} label="Use the theme's colour" @click=${() => i(void 0)}></ha-icon-button>` : g}
    </div>`;
  }
  _thresholds(t, e) {
    const i = (s) => this._emit(t.key, s);
    return l`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map(
      (s, n) => l`<div class="threshold">
          <ha-input
            class="threshold-value"
            type="number"
            label="From"
            .value=${String(s.value)}
            @input=${(r) => {
        const a = [...e];
        a[n] = { ...s, value: parseFloat(r.target.value) || 0 }, i(a);
      }}
          ></ha-input>
          ${this._color("Colour", s.color, (r) => {
        const a = [...e];
        a[n] = { ...s, color: r ?? s.color }, i(a);
      }, !1)}
          <ha-icon-button .path=${P.delete} label="Remove" @click=${() => i(e.filter((r, a) => a !== n))}></ha-icon-button>
        </div>`
    )}
      <ha-button appearance="plain" size="s" @click=${() => i([...e, fs()])}>
        <ha-svg-icon slot="start" .path=${P.plus}></ha-svg-icon>Add Threshold
      </ha-button>
    </div>`;
  }
  _rows(t, e, i, s, n) {
    const r = (o) => this._emit(t.key, o), a = (o) => {
      const c = new Set(this._expanded);
      c.has(o) ? c.delete(o) : c.add(o), this._expanded = c;
    };
    return l`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map((o, c) => {
      const d = this._expanded.has(o), p = (u) => {
        const m = { ...o, ...u };
        if (this._expanded.has(o)) {
          const y = new Set(this._expanded);
          y.delete(o), y.add(m), this._expanded = y;
        }
        const _ = [...e];
        _[c] = m, r(_);
      }, h = Di(o, this._friendly, "New entity");
      return l`<div class="array-item ${d ? "open" : ""}">
          <div class="array-item-header">
            <button class="reset grow row" aria-expanded=${d ? "true" : "false"} @click=${() => a(o)}>
              ${o.entity_id ? l`<ha-state-icon .hass=${this.hass} .stateObj=${this.hass.states[o.entity_id]}></ha-state-icon>` : l`<ha-icon icon="mdi:plus-circle-outline"></ha-icon>`}
              <span class="array-item-title ellipsis grow ${o.entity_id ? "" : "muted"}">${h}</span>
            </button>
            <ha-icon-button .path=${P.up} label="Move up" .disabled=${c === 0} @click=${() => r(be(e, c, -1))}></ha-icon-button>
            <ha-icon-button .path=${P.down} label="Move down" .disabled=${c === e.length - 1} @click=${() => r(be(e, c, 1))}></ha-icon-button>
            <ha-icon-button
              .path=${P.delete}
              label="Remove"
              @click=${() => {
        if (this._expanded.has(o)) {
          const u = new Set(this._expanded);
          u.delete(o), this._expanded = u;
        }
        r(e.filter((u, m) => m !== c));
      }}
            ></ha-icon-button>
          </div>
          <div class="array-item-content ${d ? "" : "collapsed"}">${n(o, p)}</div>
        </div>`;
    })}
      <ha-button
        appearance="plain"
        size="s"
        @click=${() => {
      const o = s();
      r([...e, o]), this._expanded = new Set(this._expanded).add(o);
    }}
      >
        <ha-svg-icon slot="start" .path=${P.plus}></ha-svg-icon>${i}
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
    return this._rows(t, e, "Add Status Entity", ys, (i, s) => l`
      ${this._entity(i.entity_id, (n) => s({ entity_id: n }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(n) => s({ label: n.target.value })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(n) => s({ icon: n.detail.value || void 0 })}></ha-icon-picker>
    `);
  }
  _progressItems(t, e) {
    return this._rows(t, e, "Add Progress Item", bs, (i, s) => l`
      ${this._entity(i.entity_id, (n) => s({ entity_id: n }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(n) => s({ label: n.target.value })}></ha-input>
      <ha-input type="number" label="Target" .value=${i.target !== void 0 ? String(i.target) : "100"} @input=${(n) => s({ target: parseFloat(n.target.value) || 100 })}></ha-input>
      <ha-input label="Unit" .value=${i.unit ?? ""} placeholder="None" @input=${(n) => s({ unit: n.target.value || void 0 })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(n) => s({ icon: n.detail.value || void 0 })}></ha-icon-picker>
      ${this._color("Colour", At(i.color) ? i.color : void 0, (n) => s({ color: n }), !0)}
    `);
  }
};
ie.styles = [
  Ce,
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
ke([
  k({ attribute: !1 })
], ie.prototype, "hass", 2);
ke([
  k({ attribute: !1 })
], ie.prototype, "schema", 2);
ke([
  k({ attribute: !1 })
], ie.prototype, "widget", 2);
ke([
  f()
], ie.prototype, "_expanded", 2);
ie = ke([
  se("gm-widget-options")
], ie);
var Ds = Object.defineProperty, As = Object.getOwnPropertyDescriptor, $ = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? As(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && Ds(e, i, n), n;
};
const qe = "__shared__", Os = 3, Ot = ["values", "home", "time", "history", "pictures", "custom"];
let b = class extends V {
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
    }, this._stillUrl = null, this._animationUrl = null, this._themeTiles = /* @__PURE__ */ new Map(), this._width = 1200, this._dragFrom = null, this._selectedDeviceId = null, this._overridesDraft = {}, this._savedOverrides = "{}", this._previewWidth = 240, this._previewHeight = 240, this._activeDragDiv = null, this._hoveredDiv = null, this._hoveredSlot = null, this._hoveredSeam = null, this._undoStack = [], this._splitPreview = null, this._mergePreview = null, this._disabledSplitHint = null, this._typingField = null, this._onKeyDown = (t) => {
      if (!(t.metaKey || t.ctrlKey) || t.shiftKey || t.key.toLowerCase() !== "z") return;
      const e = t.composedPath()[0];
      e instanceof HTMLElement && (e.isContentEditable || e.tagName === "INPUT" || e.tagName === "TEXTAREA") || this._selectedDeviceId || this._undoStack.length && (t.preventDefault(), this._undo());
    }, this._queue = new _i(
      (t) => this.api.render(t, { problems: !0, ...this._renderScope() }),
      (t) => {
        const e = t.result !== this._preview.result;
        e && (this._stillUrl = t.result ? _t(t.result) : null), this._preview = t, e && t.result && this._autoplay.still(t.result.animatable);
      }
    ), this._animations = new Zi(), this._autoplay = new Yi({
      fetch: (t) => this.api.render(t, { animate: !0, ...this._renderScope() }),
      onChange: (t) => {
        var e;
        t.result !== this._animation.result && (this._animationUrl = (e = t.result) != null && e.animated ? _t(t.result) : null), this._animation = t;
      },
      key: (t) => this._scopeKey(t),
      cache: this._animations,
      keep: Ki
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
    return `${Ji(t)}|${e.entryId ?? ""}|${JSON.stringify(e.overrides ?? {})}`;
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
    var s, n;
    const e = this._overridesDraft[t] ?? {}, i = {};
    for (const [r, a] of Object.entries(e)) {
      const o = {};
      (s = a.entity_id) != null && s.trim() && (o.entity_id = a.entity_id.trim()), (n = a.label) != null && n.trim() && (o.label = a.label.trim()), Object.keys(o).length && (i[r] = o);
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
      const n = (i = s.view_overrides) == null ? void 0 : i[t];
      if (!n || !Object.keys(n).length) continue;
      const r = {};
      for (const [a, o] of Object.entries(n))
        r[a] = { ...o };
      e[s.entry_id] = r;
    }
    this._overridesDraft = e, this._savedOverrides = JSON.stringify(this._allCleanedOverrides());
  }
  _selectDevice(t) {
    this._selectedDeviceId !== t && (this._selectedDeviceId = t, t !== null && (this._tab = "widget", this._changingType = !1), this._autoplay.edit(this._draft), this._queue.now(this._draft));
  }
  _setSlotOverride(t, e, i) {
    const s = String(e), n = this._overridesDraft[t] ?? {}, r = { ...n[s] ?? {}, ...i };
    r.entity_id || delete r.entity_id, r.label || delete r.label;
    const a = { ...n };
    Object.keys(r).length ? a[s] = r : delete a[s];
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
  willUpdate(t) {
    var e;
    t.has("view") && this.view && this.view.id !== ((e = this._draft) == null ? void 0 : e.id) && (this._draft = De(this.view), this._saved = JSON.stringify(this._draft), this._undoStack = [], this._splitPreview = null, this._mergePreview = null, this._typingField = null, this._slot = 0, this._initOverrides(this.view.id), this._selectedDeviceId = this.initialDeviceId && this.devices.some(
      (i) => i.entry_id === this.initialDeviceId && i.assigned_views.includes(this.view.id)
    ) ? this.initialDeviceId : null, this._autoplay.edit(this._draft), this._queue.now(this._draft));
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
    var t, e;
    window.removeEventListener("keydown", this._onKeyDown), (t = this._stopDrag) == null || t.call(this), (e = this._stopMinute) == null || e.call(this), this._queue.dispose(), this._autoplay.dispose(), this._animations.clear(), this._resize.disconnect(), clearTimeout(this._themeTimer), clearTimeout(this._typingTimer), this._themeGeneration += 1, super.disconnectedCallback();
  }
  // ---- edits ---------------------------------------------------------------
  get _slotCount() {
    var t;
    return this._draft.layout === "custom" && ((t = this._draft.custom_slots) != null && t.length) ? this._draft.custom_slots.length : Ke(this.config, this._draft.layout);
  }
  _logicalRects() {
    var e, i;
    if (this._draft.layout === "custom" && ((e = this._draft.custom_slots) != null && e.length))
      return this._draft.custom_slots;
    const t = ((i = this.config.layout_types[this._draft.layout]) == null ? void 0 : i.rects) ?? [[0, 0, 1, 1]];
    return ns(t);
  }
  /**
   * Re-key per-display slot overrides so they follow their widgets when a
   * split, merge or swap moves the slots. Two slots landing on one (a merge)
   * go to the last write, so the caller lists the surviving slot last.
   */
  _remapOverrides(t) {
    const e = {};
    for (const [i, s] of Object.entries(this._overridesDraft)) {
      const n = {};
      for (const r of Object.keys(s).sort((a, o) => Number(o) - Number(a)))
        n[String(t(Number(r)))] = s[r];
      Object.keys(n).length && (e[i] = n);
    }
    this._overridesDraft = e;
  }
  _cloneOverrides() {
    return JSON.parse(JSON.stringify(this._overridesDraft));
  }
  _splitCell(t, e, i = 2) {
    const s = this._logicalRects();
    if (!(e === "h" ? Ve(s, t, this._previewWidth, i) : Be(s, t, this._previewHeight, i))) return;
    this._splitPreview = null, this._slot = t;
    const r = i - 1;
    this._edit(rs(this._draft, s, t, e, i)), this._remapOverrides((a) => a <= t ? a : a + r);
  }
  _mergePair(t, e) {
    const i = this._logicalRects();
    this._mergePreview = null;
    const { view: s, selectedSlot: n } = ds(this._draft, i, t, e), r = Math.min(t, e), a = Math.max(t, e);
    this._slot = n, this._edit(s), this._remapOverrides((o) => o === a ? r : o < a ? o : o - 1);
  }
  _swapSlots(t, e) {
    this._edit(yi(this._draft, t, e)), this._remapOverrides((i) => i === t ? e : i === e ? t : i);
  }
  _undo() {
    if (!this._undoStack.length) return;
    const t = this._undoStack[this._undoStack.length - 1];
    this._undoStack = this._undoStack.slice(0, -1), this._splitPreview = null, this._mergePreview = null, this._typingField = null, this._draft = t.view, this._overridesDraft = t.overrides, this._slot = Math.min(this._slot, this._slotCount - 1), this._autoplay.edit(t.view), this._queue.now(t.view), this._tab === "view" && this._scheduleThemeTiles();
  }
  _startDividerDrag(t, e) {
    t.stopPropagation(), t.preventDefault();
    const i = t.currentTarget.closest(".overlay");
    if (!i) return;
    const s = { view: De(this._draft), overrides: this._cloneOverrides() };
    let n = !1;
    const r = this._logicalRects();
    let a = { ...e }, o = r;
    this._activeDragDiv = a;
    const c = i.getBoundingClientRect(), d = (h) => {
      const u = e.axis === "v" ? (h.clientX - c.left) / c.width : (h.clientY - c.top) / c.height, { view: m, pos: _ } = cs(
        this._draft,
        o,
        a,
        u,
        this._previewWidth,
        this._previewHeight
      );
      _ !== a.pos && m.custom_slots && (n = !0, a = { ...a, pos: _ }, o = m.custom_slots, this._activeDragDiv = a, this._edit(m, { render: !1, record: !1 }));
    }, p = () => {
      this._stopDrag = void 0, this._activeDragDiv = null, window.removeEventListener("pointermove", d), window.removeEventListener("pointerup", p), window.removeEventListener("pointercancel", p), n && (this._undoStack = [...this._undoStack.slice(-39), s], this._autoplay.edit(this._draft), this._queue.now(this._draft));
    };
    window.addEventListener("pointermove", d), window.addEventListener("pointerup", p), window.addEventListener("pointercancel", p), this._stopDrag = p;
  }
  _edit(t, { render: e = !0, record: i = !0 } = {}) {
    i && this._draft && (this._undoStack = [
      ...this._undoStack.slice(-39),
      { view: De(this._draft), overrides: this._cloneOverrides() }
    ], this._typingField = null), this._draft = t, e && (this._autoplay.edit(t), this._queue.request(t)), this._tab === "view" && !this._activeDragDiv && this._scheduleThemeTiles();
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
    this._edit(fi(this._draft, this._slot, t, e)), this._changingType = !1;
  }
  _setLayout(t) {
    const e = { ...this._draft, layout: t };
    t !== "custom" && delete e.custom_slots, this._edit(e), this._slot = Math.min(this._slot, Ke(this.config, t) - 1);
  }
  // ---- save / leave ----------------------------------------------------------
  _notify(t) {
    this.dispatchEvent(
      new CustomEvent("hass-notification", { detail: { message: t }, bubbles: !0, composed: !0 })
    );
  }
  async _save() {
    if (this._saving) return;
    const t = this._draft, e = JSON.stringify(t) !== this._saved, i = this._allCleanedOverrides(), s = JSON.parse(this._savedOverrides), n = this._assignedDevices.filter(
      (o) => JSON.stringify(i[o.entry_id] ?? {}) !== JSON.stringify(s[o.entry_id] ?? {})
    );
    this._saving = !0;
    const r = [], a = [];
    try {
      if (e)
        try {
          await this.api.updateView(t), this._saved = JSON.stringify(t), this.dispatchEvent(new CustomEvent("saved", { detail: De(t) }));
        } catch (o) {
          r.push(H(o));
        }
      for (const o of n) {
        try {
          await this.api.setViewOverrides(
            o.entry_id,
            t.id,
            i[o.entry_id] ?? {}
          );
        } catch (p) {
          a.push(o.name), r.push(H(p));
          continue;
        }
        const c = i[o.entry_id];
        c && Object.keys(c).length ? s[o.entry_id] = c : delete s[o.entry_id];
        const d = {};
        for (const p of this._assignedDevices)
          s[p.entry_id] && (d[p.entry_id] = s[p.entry_id]);
        this._savedOverrides = JSON.stringify(d), this.dispatchEvent(new CustomEvent("devices-changed", { bubbles: !0, composed: !0 }));
      }
      if (r.length) {
        const o = a.length ? ` and ${a.join(", ")}` : "";
        this._notify(`Couldn't save "${t.name}"${o}: ${r[0]}`);
      } else
        this._notify(`Saved "${t.name}"`);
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
    const t = ++this._themeGeneration, e = this._draft, i = (n) => `${n}|${e.layout}|${JSON.stringify(e.custom_slots ?? null)}|${JSON.stringify(e.widgets)}`, s = Object.keys(this.config.themes).filter((n) => !this._themeTiles.has(i(n)));
    await Fe(s, 2, async (n) => {
      if (t === this._themeGeneration)
        try {
          const r = await this.api.render({ ...e, theme: n });
          if (t !== this._themeGeneration) return;
          this._themeTiles = new Map(this._themeTiles).set(i(n), Ge(r.image));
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
        <ha-icon-button .path=${P.back} label="Back" @click=${() => this.requestLeave()}></ha-icon-button>
        <input
          class="title-input"
          aria-label="View name"
          .value=${this._draft.name}
          @input=${(e) => this._editText(
      { ...this._draft, name: e.target.value },
      "title",
      !1
    )}
        />
        ${this.dirty ? l`<span class="unsaved" title="Unsaved changes"
              ><span class="dot"></span><span class="unsaved-text">Unsaved changes</span></span
            >` : g}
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
    const e = this._previewWidth || 240, i = this._previewHeight || 240, s = 2 / e, n = 2 / i, r = 1 - 2 * s, a = 1 - 2 * n, o = 4 / e, c = 4 / i, d = 2e-3;
    return t.map(([p, h, u, m]) => {
      const _ = s + p * r + (p > d ? o : 0), y = n + h * a + (h > d ? c : 0), A = s + (p + u) * r - (p + u < 1 - d ? o : 0), M = n + (h + m) * a - (h + m < 1 - d ? c : 0);
      return [_, y, Math.max(0.01, A - _), Math.max(0.01, M - y)];
    });
  }
  _rects() {
    var i, s, n, r;
    const t = this._slotCount;
    if (this._activeDragDiv && this._draft.layout === "custom" && ((i = this._draft.custom_slots) != null && i.length))
      return this._insetCustomRects(this._draft.custom_slots.slice(0, t));
    const e = (s = this._preview.result) == null ? void 0 : s.slots;
    return e && e.length === t ? e.map(([a, o, c, d]) => [a / 240, o / 240, (c - a) / 240, (d - o) / 240]) : this._draft.layout === "custom" && ((n = this._draft.custom_slots) != null && n.length) ? this._insetCustomRects(this._draft.custom_slots.slice(0, t)) : (((r = this.config.layout_types[this._draft.layout]) == null ? void 0 : r.rects) ?? []).slice(0, t);
  }
  _slotName(t) {
    const e = X(this._draft, t), i = e != null && e.type ? this.config.widget_types[e.type] : void 0, s = i ? [i.name, e == null ? void 0 : e.label].filter(Boolean).join(", ") : "Empty";
    return `Slot ${t + 1}: ${s}`;
  }
  /** What the last still found wrong with each cell, phrased for the editor. */
  _cellProblems() {
    var t;
    return ts((t = this._preview.result) == null ? void 0 : t.problems, (e) => {
      var s;
      const i = (s = X(this._draft, e)) == null ? void 0 : s.type;
      return {
        schema: i ? this.config.widget_types[i] : void 0,
        entityName: (n) => {
          var a;
          const r = (a = this.hass.states[n]) == null ? void 0 : a.attributes.friendly_name;
          return typeof r == "string" && r ? r : void 0;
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
            ><ha-svg-icon .path=${P.play}></ha-svg-icon>Animated</span
          >` : g}
      <span class="sr-only" aria-live="polite">${Gi(e, !!(t != null && t.animated))}</span>
    `;
  }
  /** What the display does with the animation, only when it matters. */
  _renderAnimationAlerts() {
    var n;
    const { result: t, loading: e, error: i } = this._animation;
    if (!((n = this._preview.result) != null && n.animatable)) return g;
    const s = Fi(this.devices, this._draft.id, this.hass.states);
    return l`
      ${i && !e ? l`<ha-alert alert-type="error" title="Animation failed">
            ${i}
            <ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>
          </ha-alert>` : g}
      ${t && t.animatable && !t.animated ? l`<ha-alert alert-type="warning">
            ${t.too_large && t.gif_bytes !== null ? `The animation is ${ft(t.gif_bytes)}, over the display's ${ft(t.max_bytes)} upload limit, so the display shows this still frame instead. A shorter loop or less movement makes it smaller.` : "The animation couldn't be rendered, so the display shows this still frame instead."}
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
    if (t.length > Os) {
      const e = [
        { value: qe, label: "Shared (all displays)" },
        ...t.map((n) => {
          const r = Object.keys(this._cleanedOverrides(n.entry_id)).length;
          return {
            value: n.entry_id,
            label: r ? `${n.name} · customized` : n.name
          };
        })
      ], i = e.map((n) => n.value), s = this._selectedDeviceId ?? qe;
      return l`<ha-select
        class="scope-select"
        label="Display"
        .value=${s}
        .options=${e}
        @selected=${(n) => {
        const r = et(n.detail, i);
        r && r !== s && this._selectDevice(r === qe ? null : r);
      }}
        @closed=${(n) => n.stopPropagation()}
      >
        ${e.map((n) => l`<mwc-list-item value=${n.value}>${n.label}</mwc-list-item>`)}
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
    const t = hs(this._logicalRects(), this.devices, this._draft.id);
    return t.length ? l`<ha-alert alert-type="warning">
      Some cells in this custom layout are under ${ye}×${$e} px on
      ${t.join(", ")} and may look cramped there.
    </ha-alert>` : g;
  }
  _renderStage(t) {
    const e = this._screenSize(t), i = xi(this._draft, this._slotCount), s = this._animationUrl || this._stillUrl, n = this._draft.widgets.every((o) => !o.type), r = this._cellProblems(), a = this._selectedDeviceId ? this._cleanedOverrides(this._selectedDeviceId) : {};
    return l`
      <div class="stage-inner">
        ${this._renderDisplayScope()}
        <gm-screen
          .src=${s}
          .size=${e}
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
            ${this._rects().map(([o, c, d, p], h) => {
      var M;
      const u = X(this._draft, h), m = h === this._slot, _ = r.get(h) ?? [], y = is(_), A = !!a[String(h)];
      return l`<button
                class="slot-hit ${m ? "selected" : ""} ${u != null && u.type ? "" : "empty"} ${this._dragFrom !== null && this._dragFrom !== h ? "drop" : ""}"
                style="left:${o * 100}%;top:${c * 100}%;width:${d * 100}%;height:${p * 100}%"
                role="option"
                aria-selected=${m ? "true" : "false"}
                aria-label=${y ? `${this._slotName(h)}, ${B(_.length, "problem")}` : this._slotName(h)}
                title=${y ? _.map((w) => w.text).join(`
`) : g}
                tabindex=${m ? 0 : -1}
                draggable=${u != null && u.type && !this._selectedDeviceId ? "true" : "false"}
                @mouseenter=${() => {
        this._hoveredSlot = h, this._hoveredDiv = null, this._hoveredSeam = null, this._mergePreview = null, this._disabledSplitHint = null;
      }}
                @click=${() => this._select(h)}
                @dragstart=${(w) => {
        var W;
        this._selectedDeviceId || (this._dragFrom = h, (W = w.dataTransfer) == null || W.setData("text/plain", String(h)));
      }}
                @dragend=${() => this._dragFrom = null}
                @dragover=${(w) => w.preventDefault()}
                @drop=${(w) => {
        w.preventDefault(), !this._selectedDeviceId && this._dragFrom !== null && this._dragFrom !== h && (this._swapSlots(this._dragFrom, h), this._slot = h), this._dragFrom = null;
      }}
              >
                ${u != null && u.type ? g : l`<ha-svg-icon .path=${P.plus}></ha-svg-icon>`}
                ${A ? l`<span class="slot-override-dot" title="Customized for ${((M = this._selectedDevice) == null ? void 0 : M.name) ?? "this display"}"></span>` : g}
                ${y ? l`<span class="slot-problem ${y}" aria-hidden="true"
                      ><ha-icon
                        .icon=${y === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
                      ></ha-icon
                    ></span>` : g}
              </button>`;
    })}
            ${(() => {
      if (this._selectedDeviceId) return g;
      const o = this._logicalRects(), c = this._rects(), d = kt(o, "cell"), p = kt(o, "aligned").filter(
        (v) => v.before.length > 1 || v.after.length > 1
      ), h = (v) => v.axis === "v" ? `left:${v.pos * 100}%;top:${v.span[0] * 100}%;height:${(v.span[1] - v.span[0]) * 100}%` : `top:${v.pos * 100}%;left:${v.span[0] * 100}%;width:${(v.span[1] - v.span[0]) * 100}%`, u = this._hoveredSlot ?? this._slot, m = c[u], _ = o[u], y = _ ? Math.round(_[2] * this._previewWidth) : 0, A = _ ? Math.round(_[3] * this._previewHeight) : 0, M = o.length >= ve, w = Ve(o, u, this._previewWidth, 2), W = Ve(o, u, this._previewWidth, 3), he = Be(o, u, this._previewHeight, 2), qt = Be(o, u, this._previewHeight, 3), it = M ? `Maximum ${ve} cells reached` : `Too narrow to split (${y}px wide; needs ≥${ye * 2}px)`, st = M ? `Maximum ${ve} cells reached` : `Too short to split (${A}px tall; needs ≥${$e * 2}px)`, j = this._splitPreview, L = j ? c[j.slot] : null, nt = 4 / (this._previewWidth || 240), rt = 4 / (this._previewHeight || 240), Wt = j && L ? Array.from({ length: j.parts }, (v, S) => {
        const E = S / j.parts, z = (S + 1) / j.parts;
        if (j.axis === "h") {
          const Se = L[0] + L[2] * E + (S > 0 ? nt : 0), Le = L[0] + L[2] * z - (S < j.parts - 1 ? nt : 0);
          return `left:${Se * 100}%;top:${L[1] * 100}%;width:${Math.max(0.01, Le - Se) * 100}%;height:${L[3] * 100}%`;
        }
        const C = L[1] + L[3] * E + (S > 0 ? rt : 0), I = L[1] + L[3] * z - (S < j.parts - 1 ? rt : 0);
        return `left:${L[0] * 100}%;top:${C * 100}%;width:${L[2] * 100}%;height:${Math.max(0.01, I - C) * 100}%`;
      }) : [], re = this._mergePreview;
      let ze = "";
      if (re && c[re[0]] && c[re[1]]) {
        const v = c[re[0]], S = c[re[1]], E = Math.min(v[0], S[0]), z = Math.min(v[1], S[1]), C = Math.max(v[0] + v[2], S[0] + S[2]), I = Math.max(v[1] + v[3], S[1] + S[3]);
        ze = `left:${E * 100}%;top:${z * 100}%;width:${(C - E) * 100}%;height:${(I - z) * 100}%`;
      }
      const Te = !re && !j ? this._activeDragDiv ?? this._hoveredDiv : null, at = (v) => {
        const S = v.map((U) => c[U]).filter(Boolean);
        if (!S.length) return null;
        const E = Math.min(...S.map((U) => U[0])), z = Math.min(...S.map((U) => U[1])), C = Math.max(...S.map((U) => U[0] + U[2])), I = Math.max(...S.map((U) => U[1] + U[3])), Se = Math.round((C - E) * this._previewWidth), Le = Math.round((I - z) * this._previewHeight);
        return {
          style: `left:${E * 100}%;top:${z * 100}%;width:${(C - E) * 100}%;height:${(I - z) * 100}%`,
          dim: `${Se}×${Le}`
        };
      }, Ft = Te ? [at(Te.before), at(Te.after)].filter(
        (v) => v !== null
      ) : [];
      let K = null;
      return this._activeDragDiv || (this._mergePreview ? K = { text: "Click to merge these two cells" } : this._splitPreview ? K = {
        text: `Click to split into ${this._splitPreview.parts} ${this._splitPreview.axis === "h" ? "columns" : "rows"}`
      } : this._disabledSplitHint ? K = { text: this._disabledSplitHint, disabled: !0 } : this._hoveredDiv && (K = {
        text: this._hoveredDiv.before.length > 1 || this._hoveredDiv.after.length > 1 ? "Drag to resize entire seam" : "Drag to resize this cell edge"
      })), l`
                ${j ? Wt.map((v) => l`<div class="ghost-merge-box" style=${v}></div>`) : g}
                ${ze ? l`<div class="ghost-merge-box" style=${ze}></div>` : g}
                ${Ft.map(
        (v) => l`<div class="ghost-merge-box" style=${v.style}>
                    ${this._activeDragDiv ? l`<span class="resize-dim">${v.dim}</span>` : g}
                  </div>`
      )}
                ${this._activeDragDiv ? l`<div
                      class="layout-divider dragging ${this._activeDragDiv.axis}"
                      style=${h(this._activeDragDiv)}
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
                        aria-label=${w ? "Split into 2 columns" : it}
                        @mouseenter=${() => {
        w ? (this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "h", parts: 2 }) : this._disabledSplitHint = it;
      }}
                        @mouseleave=${() => {
        this._splitPreview = null, this._disabledSplitHint = null;
      }}
                        @click=${() => {
        w && this._splitCell(u, "h", 2);
      }}
                      >Split ⬌</button>
                      ${W ? l`<button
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
                        class="reset pill-icon ${he ? "" : "disabled"}"
                        aria-disabled=${he ? "false" : "true"}
                        aria-label=${he ? "Split into 2 rows" : st}
                        @mouseenter=${() => {
        he ? (this._disabledSplitHint = null, this._splitPreview = { slot: u, axis: "v", parts: 2 }) : this._disabledSplitHint = st;
      }}
                        @mouseleave=${() => {
        this._splitPreview = null, this._disabledSplitHint = null;
      }}
                        @click=${() => {
        he && this._splitCell(u, "v", 2);
      }}
                      >Split ⬍</button>
                      ${qt ? l`<button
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
                ${d.map((v) => {
        const S = `${v.axis}:${Math.round(v.pos * 100)}`, E = this._mergePreview !== null && this._mergePreview[0] === v.before[0] && this._mergePreview[1] === v.after[0], z = this._hoveredSeam === S;
        return l`<div
                    class="layout-divider ${v.axis} ${z ? "seam-hint" : ""} ${E ? "merging-hide-line" : ""}"
                    style=${h(v)}
                    role="separator"
                    aria-orientation=${v.axis === "v" ? "vertical" : "horizontal"}
                    aria-label="Drag to resize this cell edge"
                    @mouseenter=${() => {
          this._hoveredSeam = S, this._hoveredDiv = v;
        }}
                    @mouseleave=${() => {
          this._hoveredDiv = null, this._mergePreview = null, this._hoveredSeam === S && (this._hoveredSeam = null);
        }}
                    @pointerdown=${(C) => this._startDividerDrag(C, v)}
                  >
                    <button
                      type="button"
                      class="reset merge-chip"
                      aria-label="Merge these two cells"
                      @pointerdown=${(C) => C.stopPropagation()}
                      @mouseenter=${() => this._mergePreview = [v.before[0], v.after[0]]}
                      @mouseleave=${() => this._mergePreview = null}
                      @click=${(C) => {
          C.stopPropagation(), this._mergePair(v.before[0], v.after[0]);
        }}
                    >
                      ${v.axis === "v" ? "⇄" : "⇅"}
                    </button>
                  </div>`;
      })}
                ${p.map((v) => {
        const S = `${v.axis}:${Math.round(v.pos * 100)}`, E = d.some(
          (I) => I.axis === v.axis && Math.abs(I.pos - v.pos) < 0.015
        ), z = this._hoveredSeam === S, C = E && z;
        return l`<div
                    class="layout-divider full-seam ${v.axis} ${z ? "active-seam" : ""}"
                    style=${h(v)}
                  >
                    <div
                      class="junction-hit ${v.axis} ${E ? "" : "full"} ${C ? "hint" : ""}"
                      role="separator"
                      aria-orientation=${v.axis === "v" ? "vertical" : "horizontal"}
                      aria-label="Drag to resize entire seam"
                      @mouseenter=${() => {
          this._hoveredSeam = S, this._hoveredDiv = v;
        }}
                      @mouseleave=${() => {
          this._hoveredDiv = null, this._hoveredSeam === S && (this._hoveredSeam = null);
        }}
                      @pointerdown=${(I) => this._startDividerDrag(I, v)}
                    >
                      ${E ? l`<span class="seam-chip" aria-hidden="true"
                            >${v.axis === "v" ? "⇔" : "⇕"}</span
                          >` : g}
                    </div>
                  </div>`;
      })}
                ${K ? l`<div
                      class="action-hint ${K.disabled ? "disabled" : ""}"
                      role="status"
                      aria-live="polite"
                    >
                      ${K.text}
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
        <div class="stage-caption">
          ${n ? l`<p><strong>Pick a cell to add a widget.</strong></p>
                <p class="muted">An empty view shows a clock on the display.</p>` : l`<p class="muted">
                ${t ? "Tap" : "Click"} a cell to edit it${t ? "" : ", drag one onto another to swap"}.
              </p>`}
        </div>
        ${this._preview.error ? l`<ha-alert alert-type="error" title="Preview failed">
              ${this._preview.error}
              <ha-button slot="action" appearance="plain" size="s" @click=${() => this._queue.now(this._draft)}>Retry</ha-button>
            </ha-alert>` : g}
        ${i.length ? l`<ha-alert alert-type="warning">
              ${B(i.length, "widget")} ${i.length === 1 ? "doesn't" : "don't"} fit
              this layout and ${i.length === 1 ? "is" : "are"} hidden.
              <ha-button
                slot="action"
                appearance="plain"
                size="s"
                @click=${() => this._edit(wi(this._draft, this._slotCount))}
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
    const t = X(this._draft, this._slot), e = t != null && t.type ? this.config.widget_types[t.type] : void 0;
    if (this._selectedDevice)
      return this._renderDisplayOverrideTab(this._selectedDevice, t, e);
    if (!(t != null && t.type) || !e || this._changingType) {
      const i = this._changingType ? void 0 : this._cellProblems().get(this._slot);
      return l`${this._renderProblems(i)}${this._renderPicker(t == null ? void 0 : t.type)}`;
    }
    return this._renderWidget(t, e);
  }
  _renderDisplayOverrideTab(t, e, i) {
    var h;
    const s = this._slot, r = (this._overridesDraft[t.entry_id] ?? {})[String(s)] ?? {}, a = Object.keys(this._cleanedOverrides(t.entry_id)).length > 0, o = !!(r.entity_id || r.label), c = (e == null ? void 0 : e.entity_id) || (typeof ((h = e == null ? void 0 : e.options) == null ? void 0 : h.entity_id) == "string" ? e.options.entity_id : void 0), d = !!(i != null && i.needs_entity) || !!c || (e == null ? void 0 : e.type) === "html" || (e == null ? void 0 : e.type) === "text", p = (i == null ? void 0 : i.uses_label) !== !1;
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
            ${d ? l`<ha-selector
                  class="entity-field"
                  .hass=${this.hass}
                  .selector=${{
      entity: i.entity_domains ? { domain: i.entity_domains } : {}
    }}
                  .value=${r.entity_id ?? ""}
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
                  .value=${r.label ?? ""}
                  @input=${(u) => this._setSlotOverride(t.entry_id, s, {
      label: u.target.value || void 0
    })}
                ></ha-input>` : g}
          `}
    `;
  }
  _badge(t, e = 40) {
    const i = bt[(t == null ? void 0 : t.category) ?? "custom"] ?? bt.custom;
    return l`<span class="icon-badge" style="--size:${e}px;--badge-color:${i}"
      ><ha-icon .icon=${(t == null ? void 0 : t.icon) ?? "mdi:widgets"}></ha-icon
    ></span>`;
  }
  _renderPicker(t) {
    const e = Object.entries(this.config.widget_types), i = Ot.map((d) => ({
      category: d,
      items: e.filter(([, p]) => (p.category ?? "custom") === d)
    })).filter((d) => d.items.length), s = e.filter(([, d]) => d.category && !Ot.includes(d.category));
    s.length && i.push({ category: "custom", items: s });
    const [, , n, r] = this._rects()[this._slot] ?? [0, 0, 1, 1], [a, o] = [n * 240, r * 240], c = ms(Bt(a, o));
    return l`
      <div class="picker-head">
        <div>
          <h3>${t ? "Change widget" : `Add a widget to slot ${this._slot + 1}`}</h3>
          <p class="muted">${t ? "The entity and label carry over." : "Pick what this cell shows."}</p>
        </div>
        ${t ? l`<ha-button appearance="plain" @click=${() => this._changingType = !1}>Cancel</ha-button>` : g}
      </div>
      ${i.map(
      (d) => l`<div class="group">
          <div class="group-title">${Ei[d.category] ?? "Other"}</div>
          <div class="tiles">
            ${d.items.map(
        ([p, h]) => l`<button
                class="reset tile focus-ring ${p === t ? "current" : ""}"
                aria-label=${h.name}
                @click=${() => this._pickType(p)}
              >
                ${this._renderTilePreview(p, h, a, o, c)}
                <span class="tile-text">
                  <span class="tile-name">${h.name}</span>
                  <span class="tile-desc">${h.description ?? ""}</span>
                </span>
              </button>`
      )}
          </div>
        </div>`
    )}
    `;
  }
  _renderTilePreview(t, e, i, s, n) {
    const r = vs(this.previews.url, this.previews.version, t, i, s), a = r && !this._brokenPreviews.has(r);
    return l`<span class="tile-preview">
      ${a ? l`<img
            src=${r}
            alt=""
            loading="lazy"
            style=${n ? `aspect-ratio:${n[0]}/${n[1]}` : ""}
            @error=${() => this._brokenPreviews = new Set(this._brokenPreviews).add(r)}
          />` : this._badge(e, 40)}
    </span>`;
  }
  _renderMiniMap() {
    const t = this._rects();
    if (t.length < 2) return g;
    const e = !!this._selectedDeviceId;
    return l`<div class="position">
      <span class="caption">Position</span>
      <div class="minimap" role="group" aria-label="Move to slot">
        ${t.map(
      ([i, s, n, r], a) => l`<button
            class="reset mini ${a === this._slot ? "here" : ""}"
            style="left:${i * 100}%;top:${s * 100}%;width:${n * 100}%;height:${r * 100}%"
            aria-label=${a === this._slot ? `Slot ${a + 1} (here)` : e ? `Select slot ${a + 1}` : `Move to slot ${a + 1}`}
            title=${a === this._slot ? "Here" : e ? `Slot ${a + 1}` : `Move to slot ${a + 1} (swaps)`}
            @click=${() => {
        if (a !== this._slot) {
          if (e) {
            this._select(a);
            return;
          }
          this._swapSlots(this._slot, a), this._slot = a;
        }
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
          @action=${() => this._edit($i(this._draft, i))}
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
            @value-changed=${(n) => this._edit(Je(this._draft, i, { entity_id: n.detail.value || void 0 }))}
          ></ha-selector>` : g}
      ${e.uses_label === !1 ? g : l`<ha-input
            class="label-input"
            label="Label"
            hint="Optional. Supports templates."
            .value=${t.label ?? ""}
            @input=${(n) => this._editText(
      Je(this._draft, i, { label: n.target.value }),
      `label:${i}`
    )}
          ></ha-input>`}
      ${(s = e.options) != null && s.length ? l`<gm-widget-options
            .hass=${this.hass}
            .schema=${e}
            .widget=${t}
            @option-change=${(n) => this._edit(bi(this._draft, i, n.detail.key, n.detail.value))}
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
              title="${i.name} · ${B(i.slots, "slot")}"
              @click=${() => this._setLayout(e)}
            >
              <svg viewBox="0 0 1 1" aria-hidden="true">
                ${i.rects.map(
        ([s, n, r, a]) => ni`<rect x=${s + 0.01} y=${n + 0.01} width=${Math.max(r - 0.02, 0.01)} height=${Math.max(a - 0.02, 0.01)} rx="0.04"></rect>`
      )}
              </svg>
              <span class="tile-name">${i.name}</span>
              <span class="tile-desc">${B(i.slots, "slot")}</span>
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
b.styles = [
  Ce,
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
$([
  k({ attribute: !1 })
], b.prototype, "hass", 2);
$([
  k({ attribute: !1 })
], b.prototype, "config", 2);
$([
  k({ attribute: !1 })
], b.prototype, "api", 2);
$([
  k({ attribute: !1 })
], b.prototype, "view", 2);
$([
  k({ attribute: !1 })
], b.prototype, "devices", 2);
$([
  k({ attribute: !1 })
], b.prototype, "initialDeviceId", 2);
$([
  k({ attribute: !1 })
], b.prototype, "previews", 2);
$([
  f()
], b.prototype, "_draft", 2);
$([
  f()
], b.prototype, "_saved", 2);
$([
  f()
], b.prototype, "_slot", 2);
$([
  f()
], b.prototype, "_tab", 2);
$([
  f()
], b.prototype, "_changingType", 2);
$([
  f()
], b.prototype, "_brokenPreviews", 2);
$([
  f()
], b.prototype, "_saving", 2);
$([
  f()
], b.prototype, "_discardOpen", 2);
$([
  f()
], b.prototype, "_preview", 2);
$([
  f()
], b.prototype, "_animation", 2);
$([
  f()
], b.prototype, "_themeTiles", 2);
$([
  f()
], b.prototype, "_width", 2);
$([
  f()
], b.prototype, "_dragFrom", 2);
$([
  f()
], b.prototype, "_selectedDeviceId", 2);
$([
  f()
], b.prototype, "_overridesDraft", 2);
$([
  f()
], b.prototype, "_savedOverrides", 2);
$([
  f()
], b.prototype, "_previewWidth", 2);
$([
  f()
], b.prototype, "_previewHeight", 2);
$([
  f()
], b.prototype, "_activeDragDiv", 2);
$([
  f()
], b.prototype, "_hoveredDiv", 2);
$([
  f()
], b.prototype, "_hoveredSlot", 2);
$([
  f()
], b.prototype, "_hoveredSeam", 2);
$([
  f()
], b.prototype, "_undoStack", 2);
$([
  f()
], b.prototype, "_splitPreview", 2);
$([
  f()
], b.prototype, "_mergePreview", 2);
$([
  f()
], b.prototype, "_disabledSplitHint", 2);
b = $([
  se("gm-view-editor")
], b);
var Ms = Object.defineProperty, Es = Object.getOwnPropertyDescriptor, O = (t, e, i, s) => {
  for (var n = s > 1 ? void 0 : s ? Es(e, i) : e, r = t.length - 1, a; r >= 0; r--)
    (a = t[r]) && (n = (s ? a(e, i, n) : a(n)) || n);
  return s && n && Ms(e, i, n), n;
};
const We = (t) => JSON.stringify([t.layout, t.theme, t.widgets]), Cs = 3e4;
let D = class extends V {
  constructor() {
    super(...arguments), this.narrow = !1, this._config = null, this._views = [], this._devices = [], this._loadError = null, this._editing = null, this._editingDeviceId = null, this._thumbs = /* @__PURE__ */ new Map(), this._failedThumbs = /* @__PURE__ */ new Set(), this._createOpen = !1, this._newName = "", this._creating = !1, this._createError = null, this._deleting = null, this._width = 1200, this._api = new mi(() => this.hass), this._thumbKeys = /* @__PURE__ */ new Map(), this._watched = /* @__PURE__ */ new Map(), this._thumbsRefreshing = !1, this._resize = new ResizeObserver((t) => {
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
      for (const n of this._devices)
        for (const r of [(e = n.entities) == null ? void 0 : e.preview, (i = n.entities) == null ? void 0 : i.display]) {
          if (!r) continue;
          const a = this.hass.states[r];
          this._watched.has(r) && this._watched.get(r) !== a && (s = !0), this._watched.set(r, a);
        }
      s && this._refreshDevices();
    }
  }
  updated(t) {
    t.has("_devices") && this._syncRecheck();
  }
  /** Re-check devices/list periodically, only while a display isn't loaded. */
  _syncRecheck() {
    const t = this.isConnected && Pi(this._devices);
    t && !this._recheck ? this._recheck = setInterval(() => {
      document.visibilityState === "visible" && this._refreshDevices();
    }, Cs) : !t && this._recheck && (clearInterval(this._recheck), this._recheck = void 0);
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
      this._loadError = H(t);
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
    const t = this._views.filter((e) => this._thumbKeys.get(e.id) !== We(e));
    for (const e of t) this._thumbKeys.set(e.id, We(e));
    await Fe(t, 3, async (e) => {
      try {
        const i = await this._api.render(e);
        if (this._thumbs = new Map(this._thumbs).set(e.id, Ge(i.image)), this._failedThumbs.has(e.id)) {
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
    document.visibilityState !== "visible" || this._editing || this._thumbsRefreshing || (this._thumbsRefreshing = !0, Fe([...this._views], 3, async (t) => {
      const e = We(t);
      try {
        const i = await this._api.render(t);
        this._thumbKeys.get(t.id) === e && (this._thumbs = new Map(this._thumbs).set(t.id, Ge(i.image)));
      } catch {
      }
    }).finally(() => this._thumbsRefreshing = !1));
  }
  // ---- view actions -------------------------------------------------------------------
  _openCreate() {
    this._newName = Mi(this._views), this._createError = null, this._createOpen = !0, this.updateComplete.then(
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
        this._createError = `Couldn't create the view: ${H(e)}`;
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
      this._notify(`Couldn't duplicate "${t.name}": ${H(e)}`);
    }
  }
  async _delete(t) {
    this._deleting = null;
    try {
      await this._api.deleteView(t.id), this._views = this._views.filter((e) => e.id !== t.id), this._notify(`Deleted "${t.name}"`), this._refreshDevices();
    } catch (e) {
      this._notify(`Couldn't delete "${t.name}": ${H(e)}`);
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
        @saved=${(n) => this._onSaved(n.detail)}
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
            <ha-svg-icon slot="start" .path=${P.plus}></ha-svg-icon>Add view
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
        const s = this._views.find((n) => n.id === i.detail);
        s && (this._editing = s, this._editingDeviceId = null);
      }}
                  @customize-view=${(i) => {
        const s = this._views.find((n) => n.id === i.detail.viewId);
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
          <div class="meta ellipsis">${Si(this._config, t)}</div>
          <div class="meta ellipsis on ${i.length ? "assigned" : ""}">
            ${i.length ? l`<ha-icon icon="mdi:monitor"></ha-icon>${i.length === 1 ? i[0].name : B(i.length, "display")}` : "Not on any display"}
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
  Ce,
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
O([
  k({ attribute: !1 })
], D.prototype, "hass", 2);
O([
  k({ type: Boolean })
], D.prototype, "narrow", 2);
O([
  k({ attribute: !1 })
], D.prototype, "route", 2);
O([
  k({ attribute: !1 })
], D.prototype, "panel", 2);
O([
  f()
], D.prototype, "_config", 2);
O([
  f()
], D.prototype, "_views", 2);
O([
  f()
], D.prototype, "_devices", 2);
O([
  f()
], D.prototype, "_loadError", 2);
O([
  f()
], D.prototype, "_editing", 2);
O([
  f()
], D.prototype, "_editingDeviceId", 2);
O([
  f()
], D.prototype, "_thumbs", 2);
O([
  f()
], D.prototype, "_failedThumbs", 2);
O([
  f()
], D.prototype, "_createOpen", 2);
O([
  f()
], D.prototype, "_newName", 2);
O([
  f()
], D.prototype, "_creating", 2);
O([
  f()
], D.prototype, "_createError", 2);
O([
  f()
], D.prototype, "_deleting", 2);
O([
  f()
], D.prototype, "_width", 2);
D = O([
  se("geekmagic-panel")
], D);
export {
  D as GeekMagicPanel
};
