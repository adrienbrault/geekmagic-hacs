/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ae = globalThis, $e = ae.ShadowRoot && (ae.ShadyCSS === void 0 || ae.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, xe = Symbol(), Se = /* @__PURE__ */ new WeakMap();
let Ke = class {
  constructor(e, i, s) {
    if (this._$cssResult$ = !0, s !== xe) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = i;
  }
  get styleSheet() {
    let e = this.o;
    const i = this.t;
    if ($e && e === void 0) {
      const s = i !== void 0 && i.length === 1;
      s && (e = Se.get(i)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), s && Se.set(i, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const ct = (t) => new Ke(typeof t == "string" ? t : t + "", void 0, xe), O = (t, ...e) => {
  const i = t.length === 1 ? t[0] : e.reduce((s, a, n) => s + ((r) => {
    if (r._$cssResult$ === !0) return r.cssText;
    if (typeof r == "number") return r;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + r + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(a) + t[n + 1], t[0]);
  return new Ke(i, t, xe);
}, ht = (t, e) => {
  if ($e) t.adoptedStyleSheets = e.map((i) => i instanceof CSSStyleSheet ? i : i.styleSheet);
  else for (const i of e) {
    const s = document.createElement("style"), a = ae.litNonce;
    a !== void 0 && s.setAttribute("nonce", a), s.textContent = i.cssText, t.appendChild(s);
  }
}, Ee = $e ? (t) => t : (t) => t instanceof CSSStyleSheet ? ((e) => {
  let i = "";
  for (const s of e.cssRules) i += s.cssText;
  return ct(i);
})(t) : t;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const { is: dt, defineProperty: pt, getOwnPropertyDescriptor: ut, getOwnPropertyNames: gt, getOwnPropertySymbols: mt, getPrototypeOf: ft } = Object, P = globalThis, Ce = P.trustedTypes, vt = Ce ? Ce.emptyScript : "", he = P.reactiveElementPolyfillSupport, K = (t, e) => t, ne = { toAttribute(t, e) {
  switch (e) {
    case Boolean:
      t = t ? vt : null;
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
} }, we = (t, e) => !dt(t, e), Te = { attribute: !0, type: String, converter: ne, reflect: !1, useDefault: !1, hasChanged: we };
Symbol.metadata ?? (Symbol.metadata = Symbol("metadata")), P.litPropertyMetadata ?? (P.litPropertyMetadata = /* @__PURE__ */ new WeakMap());
let q = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ?? (this.l = [])).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, i = Te) {
    if (i.state && (i.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((i = Object.create(i)).wrapped = !0), this.elementProperties.set(e, i), !i.noAccessor) {
      const s = Symbol(), a = this.getPropertyDescriptor(e, s, i);
      a !== void 0 && pt(this.prototype, e, a);
    }
  }
  static getPropertyDescriptor(e, i, s) {
    const { get: a, set: n } = ut(this.prototype, e) ?? { get() {
      return this[i];
    }, set(r) {
      this[i] = r;
    } };
    return { get: a, set(r) {
      const l = a == null ? void 0 : a.call(this);
      n == null || n.call(this, r), this.requestUpdate(e, l, s);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? Te;
  }
  static _$Ei() {
    if (this.hasOwnProperty(K("elementProperties"))) return;
    const e = ft(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(K("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(K("properties"))) {
      const i = this.properties, s = [...gt(i), ...mt(i)];
      for (const a of s) this.createProperty(a, i[a]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const i = litPropertyMetadata.get(e);
      if (i !== void 0) for (const [s, a] of i) this.elementProperties.set(s, a);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [i, s] of this.elementProperties) {
      const a = this._$Eu(i, s);
      a !== void 0 && this._$Eh.set(a, i);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const i = [];
    if (Array.isArray(e)) {
      const s = new Set(e.flat(1 / 0).reverse());
      for (const a of s) i.unshift(Ee(a));
    } else e !== void 0 && i.push(Ee(e));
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
    return ht(e, this.constructor.elementStyles), e;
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
    const s = this.constructor.elementProperties.get(e), a = this.constructor._$Eu(e, s);
    if (a !== void 0 && s.reflect === !0) {
      const r = (((n = s.converter) == null ? void 0 : n.toAttribute) !== void 0 ? s.converter : ne).toAttribute(i, s.type);
      this._$Em = e, r == null ? this.removeAttribute(a) : this.setAttribute(a, r), this._$Em = null;
    }
  }
  _$AK(e, i) {
    var n, r;
    const s = this.constructor, a = s._$Eh.get(e);
    if (a !== void 0 && this._$Em !== a) {
      const l = s.getPropertyOptions(a), c = typeof l.converter == "function" ? { fromAttribute: l.converter } : ((n = l.converter) == null ? void 0 : n.fromAttribute) !== void 0 ? l.converter : ne;
      this._$Em = a;
      const h = c.fromAttribute(i, l.type);
      this[a] = h ?? ((r = this._$Ej) == null ? void 0 : r.get(a)) ?? h, this._$Em = null;
    }
  }
  requestUpdate(e, i, s) {
    var a;
    if (e !== void 0) {
      const n = this.constructor, r = this[e];
      if (s ?? (s = n.getPropertyOptions(e)), !((s.hasChanged ?? we)(r, i) || s.useDefault && s.reflect && r === ((a = this._$Ej) == null ? void 0 : a.get(e)) && !this.hasAttribute(n._$Eu(e, s)))) return;
      this.C(e, i, s);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, i, { useDefault: s, reflect: a, wrapped: n }, r) {
    s && !(this._$Ej ?? (this._$Ej = /* @__PURE__ */ new Map())).has(e) && (this._$Ej.set(e, r ?? i ?? this[e]), n !== !0 || r !== void 0) || (this._$AL.has(e) || (this.hasUpdated || s || (i = void 0), this._$AL.set(e, i)), a === !0 && this._$Em !== e && (this._$Eq ?? (this._$Eq = /* @__PURE__ */ new Set())).add(e));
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
        for (const [n, r] of this._$Ep) this[n] = r;
        this._$Ep = void 0;
      }
      const a = this.constructor.elementProperties;
      if (a.size > 0) for (const [n, r] of a) {
        const { wrapped: l } = r, c = this[n];
        l !== !0 || this._$AL.has(n) || c === void 0 || this.C(n, void 0, r, c);
      }
    }
    let e = !1;
    const i = this._$AL;
    try {
      e = this.shouldUpdate(i), e ? (this.willUpdate(i), (s = this._$EO) == null || s.forEach((a) => {
        var n;
        return (n = a.hostUpdate) == null ? void 0 : n.call(a);
      }), this.update(i)) : this._$EM();
    } catch (a) {
      throw e = !1, this._$EM(), a;
    }
    e && this._$AE(i);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    var i;
    (i = this._$EO) == null || i.forEach((s) => {
      var a;
      return (a = s.hostUpdated) == null ? void 0 : a.call(s);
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
q.elementStyles = [], q.shadowRootOptions = { mode: "open" }, q[K("elementProperties")] = /* @__PURE__ */ new Map(), q[K("finalized")] = /* @__PURE__ */ new Map(), he == null || he({ ReactiveElement: q }), (P.reactiveElementVersions ?? (P.reactiveElementVersions = [])).push("2.1.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const J = globalThis, re = J.trustedTypes, ze = re ? re.createPolicy("lit-html", { createHTML: (t) => t }) : void 0, Je = "$lit$", z = `lit$${Math.random().toFixed(9).slice(2)}$`, Ye = "?" + z, _t = `<${Ye}>`, D = document, Y = () => D.createComment(""), Q = (t) => t === null || typeof t != "object" && typeof t != "function", ke = Array.isArray, bt = (t) => ke(t) || typeof (t == null ? void 0 : t[Symbol.iterator]) == "function", de = `[ 	
\f\r]`, Z = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Me = /-->/g, Pe = />/g, L = RegExp(`>|${de}(?:([^\\s"'>=/]+)(${de}*=${de}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), Oe = /'/g, Le = /"/g, Qe = /^(?:script|style|textarea|title)$/i, Xe = (t) => (e, ...i) => ({ _$litType$: t, strings: e, values: i }), o = Xe(1), yt = Xe(2), F = Symbol.for("lit-noChange"), d = Symbol.for("lit-nothing"), Ne = /* @__PURE__ */ new WeakMap(), N = D.createTreeWalker(D, 129);
function et(t, e) {
  if (!ke(t) || !t.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ze !== void 0 ? ze.createHTML(e) : e;
}
const $t = (t, e) => {
  const i = t.length - 1, s = [];
  let a, n = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", r = Z;
  for (let l = 0; l < i; l++) {
    const c = t[l];
    let h, u, p = -1, v = 0;
    for (; v < c.length && (r.lastIndex = v, u = r.exec(c), u !== null); ) v = r.lastIndex, r === Z ? u[1] === "!--" ? r = Me : u[1] !== void 0 ? r = Pe : u[2] !== void 0 ? (Qe.test(u[2]) && (a = RegExp("</" + u[2], "g")), r = L) : u[3] !== void 0 && (r = L) : r === L ? u[0] === ">" ? (r = a ?? Z, p = -1) : u[1] === void 0 ? p = -2 : (p = r.lastIndex - u[2].length, h = u[1], r = u[3] === void 0 ? L : u[3] === '"' ? Le : Oe) : r === Le || r === Oe ? r = L : r === Me || r === Pe ? r = Z : (r = L, a = void 0);
    const y = r === L && t[l + 1].startsWith("/>") ? " " : "";
    n += r === Z ? c + _t : p >= 0 ? (s.push(h), c.slice(0, p) + Je + c.slice(p) + z + y) : c + z + (p === -2 ? l : y);
  }
  return [et(t, n + (t[i] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), s];
};
class X {
  constructor({ strings: e, _$litType$: i }, s) {
    let a;
    this.parts = [];
    let n = 0, r = 0;
    const l = e.length - 1, c = this.parts, [h, u] = $t(e, i);
    if (this.el = X.createElement(h, s), N.currentNode = this.el.content, i === 2 || i === 3) {
      const p = this.el.content.firstChild;
      p.replaceWith(...p.childNodes);
    }
    for (; (a = N.nextNode()) !== null && c.length < l; ) {
      if (a.nodeType === 1) {
        if (a.hasAttributes()) for (const p of a.getAttributeNames()) if (p.endsWith(Je)) {
          const v = u[r++], y = a.getAttribute(p).split(z), $ = /([.?@])?(.*)/.exec(v);
          c.push({ type: 1, index: n, name: $[2], strings: y, ctor: $[1] === "." ? wt : $[1] === "?" ? kt : $[1] === "@" ? At : oe }), a.removeAttribute(p);
        } else p.startsWith(z) && (c.push({ type: 6, index: n }), a.removeAttribute(p));
        if (Qe.test(a.tagName)) {
          const p = a.textContent.split(z), v = p.length - 1;
          if (v > 0) {
            a.textContent = re ? re.emptyScript : "";
            for (let y = 0; y < v; y++) a.append(p[y], Y()), N.nextNode(), c.push({ type: 2, index: ++n });
            a.append(p[v], Y());
          }
        }
      } else if (a.nodeType === 8) if (a.data === Ye) c.push({ type: 2, index: n });
      else {
        let p = -1;
        for (; (p = a.data.indexOf(z, p + 1)) !== -1; ) c.push({ type: 7, index: n }), p += z.length - 1;
      }
      n++;
    }
  }
  static createElement(e, i) {
    const s = D.createElement("template");
    return s.innerHTML = e, s;
  }
}
function G(t, e, i = t, s) {
  var r, l;
  if (e === F) return e;
  let a = s !== void 0 ? (r = i._$Co) == null ? void 0 : r[s] : i._$Cl;
  const n = Q(e) ? void 0 : e._$litDirective$;
  return (a == null ? void 0 : a.constructor) !== n && ((l = a == null ? void 0 : a._$AO) == null || l.call(a, !1), n === void 0 ? a = void 0 : (a = new n(t), a._$AT(t, i, s)), s !== void 0 ? (i._$Co ?? (i._$Co = []))[s] = a : i._$Cl = a), a !== void 0 && (e = G(t, a._$AS(t, e.values), a, s)), e;
}
class xt {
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
    const { el: { content: i }, parts: s } = this._$AD, a = ((e == null ? void 0 : e.creationScope) ?? D).importNode(i, !0);
    N.currentNode = a;
    let n = N.nextNode(), r = 0, l = 0, c = s[0];
    for (; c !== void 0; ) {
      if (r === c.index) {
        let h;
        c.type === 2 ? h = new te(n, n.nextSibling, this, e) : c.type === 1 ? h = new c.ctor(n, c.name, c.strings, this, e) : c.type === 6 && (h = new St(n, this, e)), this._$AV.push(h), c = s[++l];
      }
      r !== (c == null ? void 0 : c.index) && (n = N.nextNode(), r++);
    }
    return N.currentNode = D, a;
  }
  p(e) {
    let i = 0;
    for (const s of this._$AV) s !== void 0 && (s.strings !== void 0 ? (s._$AI(e, s, i), i += s.strings.length - 2) : s._$AI(e[i])), i++;
  }
}
class te {
  get _$AU() {
    var e;
    return ((e = this._$AM) == null ? void 0 : e._$AU) ?? this._$Cv;
  }
  constructor(e, i, s, a) {
    this.type = 2, this._$AH = d, this._$AN = void 0, this._$AA = e, this._$AB = i, this._$AM = s, this.options = a, this._$Cv = (a == null ? void 0 : a.isConnected) ?? !0;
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
    e = G(this, e, i), Q(e) ? e === d || e == null || e === "" ? (this._$AH !== d && this._$AR(), this._$AH = d) : e !== this._$AH && e !== F && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : bt(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== d && Q(this._$AH) ? this._$AA.nextSibling.data = e : this.T(D.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    var n;
    const { values: i, _$litType$: s } = e, a = typeof s == "number" ? this._$AC(e) : (s.el === void 0 && (s.el = X.createElement(et(s.h, s.h[0]), this.options)), s);
    if (((n = this._$AH) == null ? void 0 : n._$AD) === a) this._$AH.p(i);
    else {
      const r = new xt(a, this), l = r.u(this.options);
      r.p(i), this.T(l), this._$AH = r;
    }
  }
  _$AC(e) {
    let i = Ne.get(e.strings);
    return i === void 0 && Ne.set(e.strings, i = new X(e)), i;
  }
  k(e) {
    ke(this._$AH) || (this._$AH = [], this._$AR());
    const i = this._$AH;
    let s, a = 0;
    for (const n of e) a === i.length ? i.push(s = new te(this.O(Y()), this.O(Y()), this, this.options)) : s = i[a], s._$AI(n), a++;
    a < i.length && (this._$AR(s && s._$AB.nextSibling, a), i.length = a);
  }
  _$AR(e = this._$AA.nextSibling, i) {
    var s;
    for ((s = this._$AP) == null ? void 0 : s.call(this, !1, !0, i); e !== this._$AB; ) {
      const a = e.nextSibling;
      e.remove(), e = a;
    }
  }
  setConnected(e) {
    var i;
    this._$AM === void 0 && (this._$Cv = e, (i = this._$AP) == null || i.call(this, e));
  }
}
class oe {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, i, s, a, n) {
    this.type = 1, this._$AH = d, this._$AN = void 0, this.element = e, this.name = i, this._$AM = a, this.options = n, s.length > 2 || s[0] !== "" || s[1] !== "" ? (this._$AH = Array(s.length - 1).fill(new String()), this.strings = s) : this._$AH = d;
  }
  _$AI(e, i = this, s, a) {
    const n = this.strings;
    let r = !1;
    if (n === void 0) e = G(this, e, i, 0), r = !Q(e) || e !== this._$AH && e !== F, r && (this._$AH = e);
    else {
      const l = e;
      let c, h;
      for (e = n[0], c = 0; c < n.length - 1; c++) h = G(this, l[s + c], i, c), h === F && (h = this._$AH[c]), r || (r = !Q(h) || h !== this._$AH[c]), h === d ? e = d : e !== d && (e += (h ?? "") + n[c + 1]), this._$AH[c] = h;
    }
    r && !a && this.j(e);
  }
  j(e) {
    e === d ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class wt extends oe {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === d ? void 0 : e;
  }
}
class kt extends oe {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== d);
  }
}
class At extends oe {
  constructor(e, i, s, a, n) {
    super(e, i, s, a, n), this.type = 5;
  }
  _$AI(e, i = this) {
    if ((e = G(this, e, i, 0) ?? d) === F) return;
    const s = this._$AH, a = e === d && s !== d || e.capture !== s.capture || e.once !== s.once || e.passive !== s.passive, n = e !== d && (s === d || a);
    a && this.element.removeEventListener(this.name, this, s), n && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    var i;
    typeof this._$AH == "function" ? this._$AH.call(((i = this.options) == null ? void 0 : i.host) ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class St {
  constructor(e, i, s) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = i, this.options = s;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    G(this, e);
  }
}
const pe = J.litHtmlPolyfillSupport;
pe == null || pe(X, te), (J.litHtmlVersions ?? (J.litHtmlVersions = [])).push("3.3.1");
const Et = (t, e, i) => {
  const s = (i == null ? void 0 : i.renderBefore) ?? e;
  let a = s._$litPart$;
  if (a === void 0) {
    const n = (i == null ? void 0 : i.renderBefore) ?? null;
    s._$litPart$ = a = new te(e.insertBefore(Y(), n), n, void 0, i ?? {});
  }
  return a._$AI(t), a;
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const U = globalThis;
class C extends q {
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
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Et(i, this.renderRoot, this.renderOptions);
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
    return F;
  }
}
var Ze;
C._$litElement$ = !0, C.finalized = !0, (Ze = U.litElementHydrateSupport) == null || Ze.call(U, { LitElement: C });
const ue = U.litElementPolyfillSupport;
ue == null || ue({ LitElement: C });
(U.litElementVersions ?? (U.litElementVersions = [])).push("4.2.1");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const V = (t) => (e, i) => {
  i !== void 0 ? i.addInitializer(() => {
    customElements.define(t, e);
  }) : customElements.define(t, e);
};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const Ct = { attribute: !0, type: String, converter: ne, reflect: !1, hasChanged: we }, Tt = (t = Ct, e, i) => {
  const { kind: s, metadata: a } = i;
  let n = globalThis.litPropertyMetadata.get(a);
  if (n === void 0 && globalThis.litPropertyMetadata.set(a, n = /* @__PURE__ */ new Map()), s === "setter" && ((t = Object.create(t)).wrapped = !0), n.set(i.name, t), s === "accessor") {
    const { name: r } = i;
    return { set(l) {
      const c = e.get.call(this);
      e.set.call(this, l), this.requestUpdate(r, c, t);
    }, init(l) {
      return l !== void 0 && this.C(r, void 0, t, l), l;
    } };
  }
  if (s === "setter") {
    const { name: r } = i;
    return function(l) {
      const c = this[r];
      e.call(this, l), this.requestUpdate(r, c, t);
    };
  }
  throw Error("Unsupported decorator location: " + s);
};
function m(t) {
  return (e, i) => typeof i == "object" ? Tt(t, e, i) : ((s, a, n) => {
    const r = a.hasOwnProperty(n);
    return a.constructor.createProperty(n, s), r ? Object.getOwnPropertyDescriptor(a, n) : void 0;
  })(t, e, i);
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function g(t) {
  return m({ ...t, state: !0, attribute: !1 });
}
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const zt = (t, e, i) => (i.configurable = !0, i.enumerable = !0, Reflect.decorate && typeof e != "object" && Object.defineProperty(t, e, i), i);
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
function Mt(t, e) {
  return (i, s, a) => {
    const n = (r) => {
      var l;
      return ((l = r.renderRoot) == null ? void 0 : l.querySelector(t)) ?? null;
    };
    return zt(i, s, { get() {
      return n(this);
    } });
  };
}
class Pt {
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
      widgets: e.widgets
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
  showView(e, i) {
    return this.send({ type: "geekmagic/devices/show_view", entry_id: e, view_id: i });
  }
  /**
   * The view as the device shows it; ``animate`` plays an animated view (a
   * GIF). ``problems`` also says what is wrong with each cell: for the
   * editor's preview only, as the checks lay HTML cells out again.
   */
  render(e, { animate: i = !1, problems: s = !1 } = {}) {
    return this.send({
      type: "geekmagic/preview/render",
      view_config: { layout: e.layout, theme: e.theme, widgets: e.widgets },
      ...i ? { animate: !0 } : {},
      ...s ? { problems: !0 } : {}
    });
  }
  callService(e, i, s) {
    return this.hass().callService(e, i, s);
  }
}
async function ve(t, e, i) {
  const s = [...t], a = Array.from({ length: Math.min(e, s.length) }, async () => {
    for (; s.length; ) await i(s.shift());
  });
  await Promise.all(a);
}
const _e = (t) => `data:image/png;base64,${t}`, Re = (t) => `data:${t.content_type};base64,${t.image}`;
class Ot {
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
      this.set({ loading: !1, error: E(s) });
    }
  }
}
function E(t) {
  return t && typeof t == "object" && "message" in t ? String(t.message) : String(t);
}
function Ue(t) {
  return JSON.parse(JSON.stringify(t));
}
function R(t, e) {
  return t.widgets.find((i) => i.slot === e);
}
function be(t, e, i) {
  const a = R(t, e) ? t.widgets.map((n) => n.slot === e ? { ...n, ...i, slot: e } : n) : [...t.widgets, { type: "", ...i, slot: e }];
  return { ...t, widgets: a };
}
function Lt(t, e, i, s = {}) {
  const a = R(t, e), n = { slot: e, type: i, options: { ...s } };
  a != null && a.entity_id && (n.entity_id = a.entity_id), a != null && a.label && (n.label = a.label);
  const r = a ? t.widgets.map((l) => l.slot === e ? n : l) : [...t.widgets, n];
  return { ...t, widgets: r };
}
function Nt(t, e, i, s) {
  const a = R(t, e), n = { ...(a == null ? void 0 : a.options) ?? {} };
  return s === void 0 ? delete n[i] : n[i] = s, be(t, e, { options: n });
}
function De(t, e, i) {
  if (e === i) return t;
  const s = t.widgets.map(
    (a) => a.slot === e ? { ...a, slot: i } : a.slot === i ? { ...a, slot: e } : a
  );
  return { ...t, widgets: s };
}
function Rt(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot !== e) };
}
function Ut(t, e) {
  return t.widgets.filter((i) => i.slot >= e && i.type);
}
function Dt(t, e) {
  return { ...t, widgets: t.widgets.filter((i) => i.slot < e) };
}
function Ht(t, e) {
  return t.widgets.filter((i) => i.type && i.slot < e).length;
}
function M(t, e, i = `${e}s`) {
  return `${t} ${t === 1 ? e : i}`;
}
function He(t) {
  return `${Math.ceil(t / 1024)} KB`;
}
function ye(t, e) {
  var i;
  return ((i = t == null ? void 0 : t.layout_types[e]) == null ? void 0 : i.slots) ?? 4;
}
function jt(t, e) {
  var n;
  const i = ((n = t == null ? void 0 : t.layout_types[e.layout]) == null ? void 0 : n.name) ?? e.layout, s = (t == null ? void 0 : t.themes[e.theme]) ?? e.theme, a = Ht(e, ye(t, e.layout));
  return `${i} · ${s} · ${M(a, "widget")}`;
}
function Vt(t, e, i) {
  return t.label ? t.label : t.entity_id ? e(t.entity_id) ?? t.entity_id : i;
}
function It(t) {
  const e = [5, 10, 15, 30, 60, 120, 300];
  return (e.includes(t) || t <= 0 ? e : [...e, t].sort((s, a) => s - a)).map((s) => ({ value: s, label: tt(s) }));
}
function tt(t) {
  return t < 60 ? `${t} s` : t % 60 === 0 ? `${t / 60} min` : `${Math.floor(t / 60)} min ${t % 60} s`;
}
function qt(t, e) {
  if (!t) return null;
  const i = t.includes("?") ? "&" : "?";
  return e ? `${t}${i}v=${encodeURIComponent(e)}` : t;
}
function Bt(t, e = "New view") {
  const i = new Set(t.map((a) => a.name));
  if (!i.has(e)) return e;
  let s = 2;
  for (; i.has(`${e} ${s}`); ) s += 1;
  return `${e} ${s}`;
}
const le = O`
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
`, je = {
  values: "#0a84ff",
  home: "#30a14e",
  time: "#ff9f0a",
  history: "#8e5cf6",
  pictures: "#e0436b",
  custom: "#5f6b7a"
}, Ft = {
  values: "Values",
  home: "Home",
  time: "Time & weather",
  history: "History",
  pictures: "Pictures",
  custom: "Custom"
}, w = {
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
function Gt(t, e = 1500) {
  const s = 6e4 - t % 6e4 + e;
  return s > 6e4 ? s - 6e4 : s;
}
function it(t, e = 1500) {
  let i;
  const s = () => {
    i = setTimeout(() => {
      s(), t();
    }, Gt(Date.now(), e));
  };
  return s(), () => clearTimeout(i);
}
const Ve = "Settings → Devices & services";
function st(t) {
  const e = t.state ?? "loaded";
  return e === "loaded" ? t.online ? { kind: "online", live: !0, label: "Online" } : { kind: "offline", live: !0, label: "Offline" } : t.disabled ? {
    kind: "disabled",
    live: !1,
    label: "Disabled",
    title: "This display is disabled",
    hint: `Enable it in ${Ve} to show your views on it again.`,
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
    hint: `Check the Home Assistant logs, then reload it from ${Ve}.`,
    alert: "error"
  };
}
function Wt(t) {
  return t.some((e) => {
    const i = st(e).kind;
    return i === "retrying" || i === "starting";
  });
}
function ee(t, e, i) {
  const s = e + i;
  if (e < 0 || e >= t.length || s < 0 || s >= t.length)
    return t;
  const a = [...t], [n] = a.splice(e, 1);
  return a.splice(s, 0, n), a;
}
function Zt(t, e, i) {
  return ee(t, e, i - e);
}
function Kt(t, e) {
  return [...t, ...e.filter((i) => !t.includes(i))];
}
function Jt(t, e) {
  return t.filter((i) => i !== e);
}
function at(t, e = []) {
  return t.filter((i) => !e.includes(i));
}
function Ie(t, e, i, s = []) {
  const a = at(t, s), n = e ? t.indexOf(e) : -1;
  if (n < 0) {
    const r = a.length ? a : t;
    return r.length ? r[i === 1 ? 0 : r.length - 1] : null;
  }
  for (let r = 1; r < t.length; r++) {
    const l = t[(n + i * r + t.length * r) % t.length];
    if (!s.includes(l)) return l;
  }
  return e;
}
function nt(t, e) {
  if (t.value !== void 0 && t.value !== null)
    return t.value;
  if (t.index !== void 0 && t.index !== null)
    return e[t.index];
}
var Yt = Object.defineProperty, Qt = Object.getOwnPropertyDescriptor, ce = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? Qt(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && Yt(e, i, a), a;
};
let W = class extends C {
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
    return o`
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
W.styles = O`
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
ce([
  m()
], W.prototype, "heading", 2);
ce([
  m({ type: Boolean, reflect: !0 })
], W.prototype, "open", 2);
ce([
  Mt("dialog")
], W.prototype, "_dialog", 2);
W = ce([
  V("gm-dialog")
], W);
const Xt = 8;
function ei(t, e, i, s = Xt) {
  const a = Math.max(s, i.width - t.right), n = Math.max(0, i.height - t.bottom - s), r = Math.max(0, t.top - s);
  return e <= n || n >= r ? { top: t.bottom, right: a, maxHeight: n } : { bottom: i.height - t.top, right: a, maxHeight: r };
}
var ti = Object.defineProperty, ii = Object.getOwnPropertyDescriptor, ie = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? ii(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && ti(e, i, a), a;
};
let H = class extends C {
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
        this._at = ei(this.getBoundingClientRect(), i.scrollHeight, s);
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
    return o`
      <ha-icon-button
        .path=${w.dots}
        .label=${this.label}
        aria-haspopup="menu"
        aria-expanded=${this._open ? "true" : "false"}
        @click=${this._toggle}
      ></ha-icon-button>
      ${this._open ? o`<div
            class="menu"
            role="menu"
            style=${this._menuStyle()}
            @click=${(t) => t.stopPropagation()}
          >
            ${this.items.map(
      (t) => o`<button
                role="menuitem"
                class=${t.danger ? "danger" : ""}
                ?disabled=${t.disabled}
                @click=${(e) => this._pick(e, t)}
              >
                ${t.icon ? o`<ha-icon .icon=${t.icon}></ha-icon>` : d}
                <span>${t.label}</span>
              </button>`
    )}
          </div>` : d}
    `;
  }
};
H.styles = O`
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
ie([
  m({ attribute: !1 })
], H.prototype, "items", 2);
ie([
  m()
], H.prototype, "label", 2);
ie([
  g()
], H.prototype, "_open", 2);
ie([
  g()
], H.prototype, "_at", 2);
H = ie([
  V("gm-menu")
], H);
var si = Object.defineProperty, ai = Object.getOwnPropertyDescriptor, I = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? ai(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && si(e, i, a), a;
};
let T = class extends C {
  constructor() {
    super(...arguments), this.src = null, this.alt = "", this.size = 240, this.imgClass = "", this.busy = !1, this.dim = !1;
  }
  render() {
    const t = this.size >= 480;
    return o`
      <div class="bezel" style="--size: ${this.size}px">
        <div class="screen">
          ${this.src ? o`<img
                class=${this.imgClass}
                src=${this.src}
                alt=${this.alt}
                draggable="false"
                style=${t ? "image-rendering: pixelated" : ""}
              />` : o`<div class="empty"><slot name="empty"></slot></div>`}
          <div class="overlay"><slot></slot></div>
          ${this.busy ? o`<div class="progress"></div>` : d}
        </div>
      </div>
    `;
  }
};
T.styles = O`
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
I([
  m()
], T.prototype, "src", 2);
I([
  m()
], T.prototype, "alt", 2);
I([
  m({ type: Number })
], T.prototype, "size", 2);
I([
  m({ attribute: "img-class" })
], T.prototype, "imgClass", 2);
I([
  m({ type: Boolean, reflect: !0 })
], T.prototype, "busy", 2);
I([
  m({ type: Boolean, reflect: !0 })
], T.prototype, "dim", 2);
T = I([
  V("gm-screen")
], T);
var ni = Object.defineProperty, ri = Object.getOwnPropertyDescriptor, S = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? ri(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && ni(e, i, a), a;
};
let A = class extends C {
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
    } catch (a) {
      this._notify(`Couldn't ${s}: ${E(a)}`);
    }
    this._changed();
  }
  // ---- actions -------------------------------------------------------------------
  async _show(t) {
    if (t) {
      try {
        await this.api.showView(this.device.entry_id, t);
      } catch (e) {
        this._notify(`Couldn't show that view: ${E(e)}`);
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
      this._rotation = i, this._notify(`Couldn't ${e}: ${E(s)}`);
    }
    this._changed();
  }
  async _setCycling(t, e) {
    const i = this._skipped;
    this._skipped = e ? i.filter((s) => s !== t) : [...i, t];
    try {
      this._skipped = (await this.api.setViewCycling(this.device.entry_id, t, e)).skipped_views;
    } catch (s) {
      this._skipped = i, this._notify(`Couldn't ${e ? "include" : "skip"} the view: ${E(s)}`);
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
      case "earlier":
        this._setRotation(ee(this._rotation, e, -1), "reorder the rotation");
        break;
      case "later":
        this._setRotation(ee(this._rotation, e, 1), "reorder the rotation");
        break;
      case "remove":
        this._setRotation(Jt(this._rotation, t), "remove the view");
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
    const t = this.device, e = st(t), i = this._state("preview"), s = this._state("active"), a = (s == null ? void 0 : s.state) === "off", n = t.display_mode === "builtin", r = i && i.state !== "unavailable" ? qt(i.attributes.entity_picture, i.state) : null, l = r && this.hass.hassUrl ? this.hass.hassUrl(r) : r, c = this.views.find((h) => h.id === t.current_view_id);
    return o`
      <ha-card outlined>
        <div class="top ${this.narrow ? "narrow" : ""}">
          <gm-screen
            .src=${l}
            .size=${this.narrow ? 200 : 184}
            alt="${t.name}'s screen"
            ?dim=${!t.online || a}
          >
            <div slot="empty" class="screen-empty">
              ${t.online ? o`<ha-spinner size="s"></ha-spinner><span>Waiting for the first frame</span>` : o`<ha-icon icon=${e.kind === "disabled" ? "mdi:monitor-off" : "mdi:lan-disconnect"}></ha-icon
                    ><span>${e.label}</span>`}
            </div>
            ${a ? o`<div class="screen-badge"><ha-icon icon="mdi:pause"></ha-icon></div>` : d}
          </gm-screen>
          <div class="info">
            <div class="name-row">
              <h2 class="ellipsis">${t.name}</h2>
              <span class="status ${e.kind}">
                <span class="led"></span>${e.label}
              </span>
            </div>
            <a class="host" href="http://${t.host}" target="_blank" rel="noopener noreferrer">${t.host}</a>

            ${e.live ? t.online ? a ? o`<div class="now">
                    <span class="now-label">Paused</span>
                    <ha-button size="s" appearance="filled" @click=${() => this._service("switch", "turn_on", { entity_id: s.entity_id }, "resume")}>Resume</ha-button>
                  </div>` : n ? o`<div class="now">
                      <ha-icon icon="mdi:television-classic"></ha-icon>
                      <span class="now-label">Built-in: <strong>${t.builtin_mode ?? "firmware screen"}</strong></span>
                      ${this._rotation.length ? o`<ha-button size="s" appearance="filled" @click=${() => this._show(at(this._rotation, this._skipped)[0] ?? this._rotation[0])}>Show my views</ha-button>` : d}
                    </div>` : o`<div class="now">
                      <span class="now-label">Now showing</span>
                      <strong class="ellipsis now-view">${(c == null ? void 0 : c.name) ?? (this._rotation.length ? "—" : "Welcome screen")}</strong>
                      ${this._rotation.length > 1 ? o`<span class="stepper">
                            <ha-icon-button .path=${w.prev} label="Previous view" @click=${() => this._show(Ie(this._rotation, t.current_view_id ?? null, -1, this._skipped))}></ha-icon-button>
                            <ha-icon-button .path=${w.next} label="Next view" @click=${() => this._show(Ie(this._rotation, t.current_view_id ?? null, 1, this._skipped))}></ha-icon-button>
                          </span>` : d}
                    </div>` : o`<ha-alert alert-type="warning">Can't reach the display at ${t.host}.</ha-alert>` : this._renderNotLoaded(e)}
            ${e.live ? this._renderControls(!t.online) : d}
          </div>
        </div>
        ${this._renderRotation(e.live)}
      </ha-card>
      ${this._addOpen ? this._renderAddDialog() : d}
    `;
  }
  _renderNotLoaded(t) {
    const e = this.device.reason;
    return o`<ha-alert class="not-loaded" alert-type=${t.alert ?? "warning"} title=${t.title ?? ""}>
      ${e ? o`<div class="reason">${e}</div>` : d}
      ${t.hint ? o`<div>${t.hint}</div>` : d}
    </ha-alert>`;
  }
  _renderControls(t) {
    const e = this._state("brightness"), i = this._state("view_cycling"), s = this._state("cycle_interval"), a = this._brightness ?? Number((e == null ? void 0 : e.state) ?? NaN), n = Number((s == null ? void 0 : s.state) ?? NaN), r = It(Number.isFinite(n) ? n : 30);
    return o`<div class="controls">
      ${e && Number.isFinite(a) ? o`<div class="control">
            <ha-icon icon="mdi:brightness-6" title="Brightness"></ha-icon>
            <ha-slider
              class="grow"
              min="0"
              max="100"
              step="1"
              .value=${a}
              ?disabled=${t}
              aria-label="Brightness"
              @input=${(l) => this._brightness = Number(l.target.value)}
              @change=${async (l) => {
      const c = Number(l.target.value);
      await this._service("number", "set_value", { entity_id: e.entity_id, value: c }, "set the brightness"), this._brightness = null;
    }}
            ></ha-slider>
            <span class="value">${Math.round(a)}%</span>
          </div>` : d}
      ${i && this._rotation.length > 1 ? o`<div class="control">
            <ha-icon icon="mdi:rotate-right" title="Rotate views"></ha-icon>
            <label class="grow switch-label" for="cycle-${this.device.entry_id}">Rotate views</label>
            ${i.state === "on" && s && Number.isFinite(n) ? o`<ha-select
                  class="interval"
                  label="Every"
                  .value=${String(n)}
                  .options=${r.map((l) => ({ value: String(l.value), label: l.label }))}
                  ?disabled=${t}
                  @selected=${(l) => {
      const c = nt(l.detail, r.map((h) => String(h.value)));
      c && Number(c) !== n && this._service("number", "set_value", { entity_id: s.entity_id, value: Number(c) }, "change the interval");
    }}
                  @closed=${(l) => l.stopPropagation()}
                >
                  ${r.map((l) => o`<mwc-list-item value=${String(l.value)}>${l.label}</mwc-list-item>`)}
                </ha-select>` : d}
            <ha-switch
              id="cycle-${this.device.entry_id}"
              .checked=${i.state === "on"}
              ?disabled=${t}
              @change=${(l) => this._service("switch", l.target.checked ? "turn_on" : "turn_off", { entity_id: i.entity_id }, "change rotation")}
            ></ha-switch>
          </div>` : d}
    </div>`;
  }
  /** ``live``: the display runs, so a view can be shown now. */
  _renderRotation(t) {
    var l, c;
    const e = new Map(this.views.map((h) => [h.id, h])), i = this._rotation.filter((h) => e.has(h)), s = ((l = this._state("view_cycling")) == null ? void 0 : l.state) === "on", a = this.views.filter((h) => !this._rotation.includes(h.id)), n = this.device.display_mode === "builtin" ? null : this.device.current_view_id, r = i.filter((h) => this._skipped.includes(h)).length;
    return o`<div class="rotation">
      <div class="rotation-head">
        <span class="caption">Rotation</span>
        <span class="muted">${M(i.length, "view")}${r ? ` · ${r} skipped` : ""}</span>
        ${t ? i.length > 1 && !s ? o`<span class="muted hint">Rotation is off: tap a view to show it.</span>` : i.length > 1 ? o`<span class="muted hint">Every ${tt(Number(((c = this._state("cycle_interval")) == null ? void 0 : c.state) ?? 0))}</span>` : d : o`<span class="muted hint">Changes apply once the display is back.</span>`}
      </div>
      <div class="strip-row">
        <ha-sortable
          draggable-selector=".thumb"
          .disabled=${this.narrow}
          @item-moved=${(h) => {
      h.stopPropagation(), this._setRotation(Zt(i, h.detail.oldIndex, h.detail.newIndex), "reorder the rotation");
    }}
        >
          <div class="strip" role="list">
            ${i.map((h, u) => {
      const p = e.get(h), v = h === n, y = this._skipped.includes(h), $ = y ? `${p.name} (skipped when cycling)` : p.name;
      return o`<div class="thumb ${v ? "current" : ""} ${y ? "skipped" : ""}" role="listitem" data-view-id=${h}>
                <button
                  class="reset thumb-button focus-ring"
                  aria-current=${v ? "true" : "false"}
                  aria-label=${t ? `Show ${$} now` : $}
                  title=${v ? `${$} (on screen)` : t ? `Show ${$} now` : $}
                  aria-disabled=${t ? "false" : "true"}
                  @click=${() => t && this._show(h)}
                >
                  ${this.thumbs.get(h) ? o`<img src=${this.thumbs.get(h)} alt="" draggable="false" />` : o`<span class="skeleton"></span>`}
                  <span class="thumb-name ellipsis">${p.name}</span>
                </button>
                ${y ? o`<span class="skip-badge" title="Skipped when cycling"><ha-icon icon="mdi:debug-step-over"></ha-icon></span>` : d}
                <gm-menu
                  class="thumb-menu"
                  label="${p.name} actions"
                  .items=${[
        { key: "show", label: "Show now", icon: "mdi:monitor-eye", disabled: v || !t },
        { key: "edit", label: "Edit view", icon: "mdi:pencil" },
        { key: "earlier", label: "Move earlier", icon: "mdi:arrow-left", disabled: u === 0 },
        { key: "later", label: "Move later", icon: "mdi:arrow-right", disabled: u === i.length - 1 },
        y ? { key: "cycle", label: "Include when cycling", icon: "mdi:sync" } : { key: "skip", label: "Skip when cycling", icon: "mdi:debug-step-over" },
        { key: "remove", label: "Remove from this display", icon: "mdi:playlist-remove", danger: !0 }
      ]}
                  @action=${(k) => this._thumbAction(h, this._rotation.indexOf(h), k.detail)}
                ></gm-menu>
              </div>`;
    })}
          </div>
        </ha-sortable>
        ${a.length || !i.length ? o`<button
              class="reset add-thumb focus-ring ${i.length ? "" : "wide"}"
              @click=${() => {
      this._adding = /* @__PURE__ */ new Set(), this._addOpen = !0;
    }}
              ?disabled=${!a.length}
            >
              <ha-svg-icon .path=${w.plus}></ha-svg-icon>
              <span>${i.length ? "Add" : "Add views to show on this display"}</span>
              ${i.length ? d : o`<span class="muted">Until then it shows the welcome screen.</span>`}
            </button>` : d}
      </div>
    </div>`;
  }
  _renderAddDialog() {
    const t = this.views.filter((i) => !this._rotation.includes(i.id)), e = (i) => {
      const s = new Set(this._adding);
      s.has(i) ? s.delete(i) : s.add(i), this._adding = s;
    };
    return o`<gm-dialog open heading="Add to ${this.device.name}" @cancel=${() => this._addOpen = !1}>
      <div class="pick-grid">
        ${t.map(
      (i) => o`<label class="pick ${this._adding.has(i.id) ? "on" : ""}">
            <input type="checkbox" .checked=${this._adding.has(i.id)} @change=${() => e(i.id)} />
            ${this.thumbs.get(i.id) ? o`<img src=${this.thumbs.get(i.id)} alt="" />` : o`<span class="skeleton"></span>`}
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
      this._setRotation(Kt(this._rotation, i), "add the views");
    }}
        >Add ${this._adding.size ? M(this._adding.size, "view") : ""}</ha-button
      >
    </gm-dialog>`;
  }
};
A.styles = [
  le,
  O`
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
S([
  m({ attribute: !1 })
], A.prototype, "hass", 2);
S([
  m({ attribute: !1 })
], A.prototype, "api", 2);
S([
  m({ attribute: !1 })
], A.prototype, "device", 2);
S([
  m({ attribute: !1 })
], A.prototype, "views", 2);
S([
  m({ attribute: !1 })
], A.prototype, "thumbs", 2);
S([
  m({ type: Boolean })
], A.prototype, "narrow", 2);
S([
  g()
], A.prototype, "_rotation", 2);
S([
  g()
], A.prototype, "_skipped", 2);
S([
  g()
], A.prototype, "_addOpen", 2);
S([
  g()
], A.prototype, "_adding", 2);
S([
  g()
], A.prototype, "_brightness", 2);
A = S([
  V("gm-device-card")
], A);
function oi(t, e, i) {
  return t.filter((s) => s.assigned_views.includes(e)).filter((s) => {
    var n, r;
    const a = (n = s.entities) == null ? void 0 : n.animations;
    return a !== void 0 && ((r = i[a]) == null ? void 0 : r.state) === "off";
  }).map((s) => s.name);
}
function li(t, e) {
  return t ? "Rendering the animation…" : e ? "Playing the animation." : "";
}
const ci = (t) => JSON.stringify([t.layout, t.theme, t.widgets]), hi = (t) => t.animated || t.too_large;
class di {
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
class pi {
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
    const s = this.opts.key(i), a = this.opts.cache.get(s);
    if (a !== void 0) {
      this.set({ result: a, loading: !1, error: null });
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
      (n) => this.settle(s, { error: E(n) })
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
const ui = /* @__PURE__ */ new Set(["empty", "html_empty", "unknown_option"]), B = (t) => `“${String(t)}”`;
function qe(t) {
  return t.charAt(0).toUpperCase() + t.slice(1);
}
function ge(t) {
  return (t.texts ?? []).map((i, s) => {
    var n;
    const a = (n = t.px) == null ? void 0 : n[s];
    return a ? `${B(i)} (${a}px over)` : B(i);
  }).join(", ");
}
function me(t, e) {
  var s;
  const i = t.option ?? "";
  return ((s = e == null ? void 0 : e.options.find((a) => a.key === i)) == null ? void 0 : s.label) ?? i;
}
function gi(t, e) {
  return t == null ? `above the maximum (${e})` : e == null ? `below the minimum (${t})` : `outside ${t} to ${e}`;
}
function mi(t, e = {}) {
  if (ui.has(t.kind)) return null;
  const { schema: i } = e, s = (n = "") => {
    var r;
    return ((r = e.entityName) == null ? void 0 : r.call(e, n)) ?? n;
  }, a = (n) => ({ severity: "warning", text: n });
  switch (t.kind) {
    case "text_overflow":
      return a(`Text runs off the side of the cell: ${ge(t)}`);
    case "text_cut":
      return a(`Text is cut off at the top or bottom of the cell: ${ge(t)}`);
    case "text_ellipsis":
      return a(
        `Text doesn't fit even at the smallest size, so the display cuts it short: ${ge(t)}`
      );
    case "template_names":
      return a(
        `The template uses names that don't exist here: ${(t.names ?? []).join(", ")}. Home Assistant's own template extensions aren't available in HTML widgets.`
      );
    case "keyframes_still":
      return a("The template has @keyframes, but Animate is off: the display shows a still.");
    case "entity_missing":
      return a(`${t.entity_id} doesn't exist.`);
    case "entity_unavailable":
      return { severity: "info", text: `${s(t.entity_id)} is ${t.state}.` };
    case "not_numeric":
      return a(
        `${(i == null ? void 0 : i.name) ?? qe(t.widget ?? "This widget")} needs a number, but ${s(t.entity_id)} is ${B(t.state)}.`
      );
    case "option_value":
      return a(`${me(t, i)}: ${B(t.value)} isn't one of its choices.`);
    case "option_not_number":
      return a(`${me(t, i)}: ${B(t.value)} isn't a number.`);
    case "option_out_of_range":
      return a(
        `${me(t, i)}: ${t.value} is ${gi(t.min, t.max)}.`
      );
    case "unknown_type":
      return t.type ? a(`There is no ${B(t.type)} widget: the display leaves this cell empty.`) : null;
    case "invalid_options":
      return a("This widget's settings can't be read: the cell shows an error.");
    default:
      return a(`${qe(t.message)}${/[.!?]$/.test(t.message) ? "" : "."}`);
  }
}
function fi(t, e = () => ({})) {
  const i = /* @__PURE__ */ new Map();
  for (const s of t ?? []) {
    const a = mi(s, e(s.slot));
    if (!a) continue;
    const n = i.get(s.slot) ?? [];
    n.some((r) => r.text === a.text) || n.push(a), i.set(s.slot, n);
  }
  for (const s of i.values())
    s.sort((a, n) => +(a.severity === "info") - +(n.severity === "info"));
  return i;
}
function vi(t) {
  return t != null && t.length ? t.some((e) => e.severity === "warning") ? "warning" : "info" : null;
}
const _i = {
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
}, bi = {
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
}, rt = {
  sizes: _i,
  samples: bi
}, ot = rt.sizes, yi = rt.samples;
function Be(t, e) {
  return [t < 100, e < 100, Math.min(t, e) < 130];
}
function lt(t, e) {
  const i = Be(t, e);
  let s = "", a = 1 / 0;
  for (const [n, [r, l]] of Object.entries(ot)) {
    const h = Be(r, l).filter((u, p) => u !== i[p]).length * 10 + Math.abs(Math.log(t / r)) + Math.abs(Math.log(e / l));
    h < a && (s = n, a = h);
  }
  return s;
}
function $i(t, e, i, s, a) {
  const n = yi[i];
  return !n || !(s > 0) || !(a > 0) ? null : `${t}/${n}_${lt(s, a)}.png?v=${encodeURIComponent(e)}`;
}
function xi(t) {
  return ot[t];
}
function wi(t) {
  if (!t || t.length !== 3) return "#000000";
  const [e, i, s] = t;
  return `#${[e, i, s].map((a) => Math.max(0, Math.min(255, a)).toString(16).padStart(2, "0")).join("")}`;
}
function Fe(t) {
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
    const n = Math.min(255, parseInt(s[1], 10)), r = Math.min(255, parseInt(s[2], 10)), l = Math.min(255, parseInt(s[3], 10));
    return [n, r, l];
  }
  const a = e.match(
    /^rgb\s*\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i
  );
  if (a) {
    const n = Math.min(255, parseInt(a[1], 10)), r = Math.min(255, parseInt(a[2], 10)), l = Math.min(255, parseInt(a[3], 10));
    return [n, r, l];
  }
  return null;
}
const ki = () => ({ value: 0, color: [255, 255, 0] }), Ai = () => ({ entity_id: "", target: 100 }), Si = () => ({ entity_id: "" });
function Ei(t, e, i) {
  const s = t.visible_when;
  return s ? Object.entries(s).every(([a, n]) => {
    const r = e.find((c) => c.key === a);
    if (!r) return !0;
    const l = (i == null ? void 0 : i[a]) ?? r.default;
    return n.some((c) => c === l);
  }) : !0;
}
function Ci(t, e) {
  return t.filter((i) => Ei(i, t, e));
}
var Ti = Object.defineProperty, zi = Object.getOwnPropertyDescriptor, se = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? zi(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && Ti(e, i, a), a;
};
const Mi = (() => {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC", "Europe/London", "Europe/Paris", "America/New_York", "Asia/Tokyo"];
  }
})(), Ge = (t) => Array.isArray(t) && t.length === 3 && t.every((e) => typeof e == "number");
let j = class extends C {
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
    const t = Ci(this.schema.options ?? [], this.widget.options), e = t.filter((s) => s.type === "boolean"), i = t.filter((s) => s.type !== "boolean");
    return o`
      ${i.map((s) => this._field(s))}
      ${e.length ? o`<div class="toggles" role="group" aria-label="Show">
            ${e.map((s) => this._toggle(s))}
          </div>` : d}
    `;
  }
  _value(t) {
    var e;
    return ((e = this.widget.options) == null ? void 0 : e[t.key]) ?? t.default;
  }
  _toggle(t) {
    const e = `opt-${t.key}`;
    return o`<label class="toggle" for=${e}>
      <span>${t.label}</span>
      <ha-switch
        id=${e}
        .checked=${!!this._value(t)}
        @change=${(i) => this._emit(t.key, i.target.checked)}
      ></ha-switch>
    </label>`;
  }
  _select(t, e, i, s) {
    const a = i.map((n) => n.value);
    return o`<ha-select
      .label=${t}
      .value=${e}
      .options=${i}
      @selected=${(n) => {
      const r = nt(n.detail, a);
      r !== void 0 && r !== e && s(r);
    }}
      @closed=${(n) => n.stopPropagation()}
    >
      ${i.map((n) => o`<mwc-list-item value=${n.value}>${n.label}</mwc-list-item>`)}
    </ha-select>`;
  }
  _field(t) {
    const e = this._value(t);
    switch (t.type) {
      case "select": {
        const i = (t.options ?? []).map((s) => ({ value: s, label: s }));
        return o`<div class="field">
          ${this._select(t.label, String(e ?? ""), i, (s) => this._emit(t.key, s))}
        </div>`;
      }
      case "number":
        return o`<div class="field">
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
        return o`<div class="field">
          <ha-input
            .label=${t.label}
            .value=${e ?? ""}
            .placeholder=${t.placeholder ?? ""}
            @input=${(i) => this._emit(t.key, i.target.value)}
          ></ha-input>
        </div>`;
      case "textarea":
        return o`<div class="field">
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
        return o`<div class="field">
          <ha-icon-picker
            .hass=${this.hass}
            .label=${t.label}
            .value=${e ?? ""}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-icon-picker>
        </div>`;
      case "entity":
        return o`<div class="field">
          <ha-selector
            .hass=${this.hass}
            .selector=${{ entity: {} }}
            .value=${e ?? ""}
            .label=${t.label}
            @value-changed=${(i) => this._emit(t.key, i.detail.value || void 0)}
          ></ha-selector>
        </div>`;
      case "color":
        return o`<div class="field">
          ${this._color(t.label, Ge(e) ? e : void 0, (i) => this._emit(t.key, i), !0)}
        </div>`;
      case "timezone": {
        const i = [
          { value: "", label: "Home Assistant default" },
          ...Mi.map((s) => ({ value: s, label: s }))
        ];
        return o`<div class="field">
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
        return d;
    }
  }
  /**
   * Swatch + hex. Unset is not a colour: the device uses the theme's
   * semantic colour, so it shows hatched as "Theme default" (issue #170).
   */
  _color(t, e, i, s) {
    const a = e ? wi(e) : "", n = (r) => {
      const l = Fe(r.target.value);
      l && i(l);
    };
    return o`<div class="color">
      <label class="swatch ${a ? "" : "unset"}" style=${a ? `background:${a}` : ""} title="Pick a colour">
        <input type="color" .value=${a || "#ffffff"} @input=${n} aria-label="${t} colour" />
      </label>
      <ha-input
        class="grow"
        .label=${t}
        .value=${a}
        placeholder="Theme default"
        @change=${(r) => {
      const l = r.target.value.trim();
      if (!l) return s ? i(void 0) : void 0;
      const c = Fe(l);
      c && i(c);
    }}
      ></ha-input>
      ${s && a ? o`<ha-icon-button .path=${w.close} label="Use the theme's colour" @click=${() => i(void 0)}></ha-icon-button>` : d}
    </div>`;
  }
  _thresholds(t, e) {
    const i = (s) => this._emit(t.key, s);
    return o`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map(
      (s, a) => o`<div class="threshold">
          <ha-input
            class="threshold-value"
            type="number"
            label="From"
            .value=${String(s.value)}
            @input=${(n) => {
        const r = [...e];
        r[a] = { ...s, value: parseFloat(n.target.value) || 0 }, i(r);
      }}
          ></ha-input>
          ${this._color("Colour", s.color, (n) => {
        const r = [...e];
        r[a] = { ...s, color: n ?? s.color }, i(r);
      }, !1)}
          <ha-icon-button .path=${w.delete} label="Remove" @click=${() => i(e.filter((n, r) => r !== a))}></ha-icon-button>
        </div>`
    )}
      <ha-button appearance="plain" size="s" @click=${() => i([...e, ki()])}>
        <ha-svg-icon slot="start" .path=${w.plus}></ha-svg-icon>Add Threshold
      </ha-button>
    </div>`;
  }
  _rows(t, e, i, s, a, n) {
    const r = (c) => this._emit(t.key, c), l = (c) => {
      const h = new Set(this._expanded);
      h.has(c) ? h.delete(c) : h.add(c), this._expanded = h;
    };
    return o`<div class="array">
      <div class="array-title">${t.label}</div>
      ${e.map((c, h) => {
      const u = `${i}-${h}`, p = this._expanded.has(u), v = ($) => {
        const k = [...e];
        k[h] = { ...c, ...$ }, r(k);
      }, y = Vt(c, this._friendly, "New entity");
      return o`<div class="array-item ${p ? "open" : ""}">
          <div class="array-item-header">
            <button class="reset grow row" aria-expanded=${p ? "true" : "false"} @click=${() => l(u)}>
              ${c.entity_id ? o`<ha-state-icon .hass=${this.hass} .stateObj=${this.hass.states[c.entity_id]}></ha-state-icon>` : o`<ha-icon icon="mdi:plus-circle-outline"></ha-icon>`}
              <span class="array-item-title ellipsis grow ${c.entity_id ? "" : "muted"}">${y}</span>
            </button>
            <ha-icon-button .path=${w.up} label="Move up" .disabled=${h === 0} @click=${() => r(ee(e, h, -1))}></ha-icon-button>
            <ha-icon-button .path=${w.down} label="Move down" .disabled=${h === e.length - 1} @click=${() => r(ee(e, h, 1))}></ha-icon-button>
            <ha-icon-button .path=${w.delete} label="Remove" @click=${() => r(e.filter(($, k) => k !== h))}></ha-icon-button>
          </div>
          <div class="array-item-content ${p ? "" : "collapsed"}">${n(c, v)}</div>
        </div>`;
    })}
      <ha-button
        appearance="plain"
        size="s"
        @click=${() => {
      r([...e, a()]), this._expanded = /* @__PURE__ */ new Set([...this._expanded, `${i}-${e.length}`]);
    }}
      >
        <ha-svg-icon slot="start" .path=${w.plus}></ha-svg-icon>${s}
      </ha-button>
    </div>`;
  }
  _entity(t, e) {
    return o`<ha-selector
      .hass=${this.hass}
      .selector=${{ entity: {} }}
      .value=${t}
      .label=${"Entity"}
      @value-changed=${(i) => e(i.detail.value ?? "")}
    ></ha-selector>`;
  }
  _statusEntities(t, e) {
    return this._rows(t, e, "status", "Add Status Entity", Si, (i, s) => o`
      ${this._entity(i.entity_id, (a) => s({ entity_id: a }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(a) => s({ label: a.target.value })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(a) => s({ icon: a.detail.value || void 0 })}></ha-icon-picker>
    `);
  }
  _progressItems(t, e) {
    return this._rows(t, e, "progress", "Add Progress Item", Ai, (i, s) => o`
      ${this._entity(i.entity_id, (a) => s({ entity_id: a }))}
      <ha-input label="Label" .value=${i.label ?? ""} @input=${(a) => s({ label: a.target.value })}></ha-input>
      <ha-input type="number" label="Target" .value=${i.target !== void 0 ? String(i.target) : "100"} @input=${(a) => s({ target: parseFloat(a.target.value) || 100 })}></ha-input>
      <ha-icon-picker .hass=${this.hass} label="Icon" .value=${i.icon ?? ""} @value-changed=${(a) => s({ icon: a.detail.value || void 0 })}></ha-icon-picker>
      ${this._color("Colour", Ge(i.color) ? i.color : void 0, (a) => s({ color: a }), !0)}
    `);
  }
};
j.styles = [
  le,
  O`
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
se([
  m({ attribute: !1 })
], j.prototype, "hass", 2);
se([
  m({ attribute: !1 })
], j.prototype, "schema", 2);
se([
  m({ attribute: !1 })
], j.prototype, "widget", 2);
se([
  g()
], j.prototype, "_expanded", 2);
j = se([
  V("gm-widget-options")
], j);
var Pi = Object.defineProperty, Oi = Object.getOwnPropertyDescriptor, b = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? Oi(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && Pi(e, i, a), a;
};
const We = ["values", "home", "time", "history", "pictures", "custom"];
let f = class extends C {
  constructor() {
    super(...arguments), this.devices = [], this.previews = {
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
    }, this._stillUrl = null, this._animationUrl = null, this._themeTiles = /* @__PURE__ */ new Map(), this._width = 1200, this._dragFrom = null, this._queue = new Ot(
      (t) => this.api.render(t, { problems: !0 }),
      (t) => {
        const e = t.result !== this._preview.result;
        e && (this._stillUrl = t.result ? Re(t.result) : null), this._preview = t, e && t.result && this._autoplay.still(t.result.animatable);
      }
    ), this._animations = new di(), this._autoplay = new pi({
      fetch: (t) => this.api.render(t, { animate: !0 }),
      onChange: (t) => {
        var e;
        t.result !== this._animation.result && (this._animationUrl = (e = t.result) != null && e.animated ? Re(t.result) : null), this._animation = t;
      },
      key: ci,
      cache: this._animations,
      keep: hi
    }), this._resize = new ResizeObserver((t) => {
      var e;
      this._width = ((e = t[0]) == null ? void 0 : e.contentRect.width) ?? this._width;
    }), this._themeGeneration = 0;
  }
  /** True when the draft differs from what was last loaded or saved. */
  get dirty() {
    return JSON.stringify(this._draft) !== this._saved;
  }
  /** Back arrow: ask first if there are unsaved edits. */
  requestLeave() {
    this.dirty ? this._discardOpen = !0 : this._leave();
  }
  willUpdate(t) {
    var e;
    t.has("view") && this.view && this.view.id !== ((e = this._draft) == null ? void 0 : e.id) && (this._draft = Ue(this.view), this._saved = JSON.stringify(this._draft), this._slot = 0, this._autoplay.edit(this._draft), this._queue.now(this._draft));
  }
  connectedCallback() {
    super.connectedCallback(), this._stopMinute = it(() => {
      if (document.visibilityState !== "visible") return;
      this._queue.refresh(this._draft);
      const t = this._animation.result;
      t && !t.too_large && this._autoplay.refresh();
    }), this.updateComplete.then(() => {
      const t = this.renderRoot.querySelector(".content");
      t && this._resize.observe(t);
    });
  }
  disconnectedCallback() {
    var t;
    (t = this._stopMinute) == null || t.call(this), this._queue.dispose(), this._autoplay.dispose(), this._animations.clear(), this._resize.disconnect(), clearTimeout(this._themeTimer), this._themeGeneration += 1, super.disconnectedCallback();
  }
  // ---- edits ---------------------------------------------------------------
  get _slotCount() {
    return ye(this.config, this._draft.layout);
  }
  _edit(t, { render: e = !0 } = {}) {
    this._draft = t, e && (this._autoplay.edit(t), this._queue.request(t)), this._tab === "view" && this._scheduleThemeTiles();
  }
  _select(t) {
    this._slot = Math.max(0, Math.min(t, this._slotCount - 1)), this._changingType = !1, this._tab = "widget";
  }
  _pickType(t) {
    const e = t === "clock" ? { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone } : {};
    this._edit(Lt(this._draft, this._slot, t, e)), this._changingType = !1;
  }
  _setLayout(t) {
    const e = { ...this._draft, layout: t };
    this._edit(e), this._slot = Math.min(this._slot, ye(this.config, t) - 1);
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
    const t = this._draft;
    this._saving = !0;
    try {
      await this.api.updateView(t), this._saved = JSON.stringify(t), this._notify(`Saved "${t.name}"`), this.dispatchEvent(new CustomEvent("saved", { detail: Ue(t) }));
    } catch (e) {
      this._notify(`Couldn't save "${t.name}": ${E(e)}`);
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
    const t = ++this._themeGeneration, e = this._draft, i = (a) => `${a}|${e.layout}|${JSON.stringify(e.widgets)}`, s = Object.keys(this.config.themes).filter((a) => !this._themeTiles.has(i(a)));
    await ve(s, 2, async (a) => {
      if (t === this._themeGeneration)
        try {
          const n = await this.api.render({ ...e, theme: a });
          if (t !== this._themeGeneration) return;
          this._themeTiles = new Map(this._themeTiles).set(i(a), _e(n.image));
        } catch {
        }
    });
  }
  _themeTile(t) {
    const e = this._draft;
    return this._themeTiles.get(`${t}|${e.layout}|${JSON.stringify(e.widgets)}`);
  }
  // ---- render -----------------------------------------------------------------
  render() {
    if (!this._draft) return d;
    const t = this._width < 900;
    return o`
      <div class="toolbar editor-header">
        <ha-icon-button .path=${w.back} label="Back" @click=${() => this.requestLeave()}></ha-icon-button>
        <input
          class="title-input"
          aria-label="View name"
          .value=${this._draft.name}
          @input=${(e) => this._edit({ ...this._draft, name: e.target.value }, { render: !1 })}
        />
        ${this.dirty ? o`<span class="unsaved" title="Unsaved changes"
              ><span class="dot"></span><span class="unsaved-text">Unsaved changes</span></span
            >` : d}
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
      ${this._discardOpen ? o`<gm-dialog open heading="Discard unsaved changes?" @cancel=${() => this._discardOpen = !1}>
            Your edits to "${this._draft.name}" haven't been saved.
            <ha-button slot="actions" appearance="plain" @click=${() => this._discardOpen = !1}>Keep editing</ha-button>
            <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._leave()}>Discard</ha-button>
          </gm-dialog>` : d}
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
    var i, s;
    const t = this._slotCount, e = (i = this._preview.result) == null ? void 0 : i.slots;
    return e && e.length === t ? e.map(([a, n, r, l]) => [a / 240, n / 240, (r - a) / 240, (l - n) / 240]) : (((s = this.config.layout_types[this._draft.layout]) == null ? void 0 : s.rects) ?? []).slice(0, t);
  }
  _slotName(t) {
    const e = R(this._draft, t), i = e != null && e.type ? this.config.widget_types[e.type] : void 0, s = i ? [i.name, e == null ? void 0 : e.label].filter(Boolean).join(", ") : "Empty";
    return `Slot ${t + 1}: ${s}`;
  }
  /** What the last still found wrong with each cell, phrased for the editor. */
  _cellProblems() {
    var t;
    return fi((t = this._preview.result) == null ? void 0 : t.problems, (e) => {
      var s;
      const i = (s = R(this._draft, e)) == null ? void 0 : s.type;
      return {
        schema: i ? this.config.widget_types[i] : void 0,
        entityName: (a) => {
          var r;
          const n = (r = this.hass.states[a]) == null ? void 0 : r.attributes.friendly_name;
          return typeof n == "string" && n ? n : void 0;
        }
      };
    });
  }
  /** The selected cell's problems, one alert per severity. */
  _renderProblems(t) {
    return t != null && t.length ? ["warning", "info"].map((e) => {
      const i = t.filter((s) => s.severity === e);
      return i.length ? o`<ha-alert class="cell-problems" alert-type=${e}>
        ${i.length === 1 ? i[0].text : o`<ul>
              ${i.map((s) => o`<li>${s.text}</li>`)}
            </ul>`}
      </ha-alert>` : d;
    }) : d;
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
    if (!((i = this._preview.result) != null && i.animatable)) return d;
    const { result: t, loading: e } = this._animation;
    return o`
      ${t != null && t.animated ? o`<span class="anim-badge" aria-hidden="true"
            ><ha-svg-icon .path=${w.play}></ha-svg-icon>Animated</span
          >` : d}
      <span class="sr-only" aria-live="polite">${li(e, !!(t != null && t.animated))}</span>
    `;
  }
  /** What the display does with the animation, only when it matters. */
  _renderAnimationAlerts() {
    var a;
    const { result: t, loading: e, error: i } = this._animation;
    if (!((a = this._preview.result) != null && a.animatable)) return d;
    const s = oi(this.devices, this._draft.id, this.hass.states);
    return o`
      ${i && !e ? o`<ha-alert alert-type="error" title="Animation failed">
            ${i}
            <ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>
          </ha-alert>` : d}
      ${t && t.animatable && !t.animated ? o`<ha-alert alert-type="warning">
            ${t.too_large && t.gif_bytes !== null ? `The animation is ${He(t.gif_bytes)}, over the display's ${He(t.max_bytes)} upload limit, so the display shows this still frame instead. A shorter loop or less movement makes it smaller.` : "The animation couldn't be rendered, so the display shows this still frame instead."}
            ${t.too_large ? d : o`<ha-button slot="action" appearance="plain" size="s" @click=${() => this._autoplay.refresh()}>Retry</ha-button>`}
          </ha-alert>` : d}
      ${s.length ? o`<ha-alert alert-type="info">
            Animations are off on ${s.join(", ")}, so ${s.length === 1 ? "it shows" : "they show"}
            this view as a still. Turn on the Animations switch to play it there.
          </ha-alert>` : d}
    `;
  }
  _renderStage(t) {
    const e = this._screenSize(t), i = Ut(this._draft, this._slotCount), s = this._animationUrl || this._stillUrl, a = this._draft.widgets.every((r) => !r.type), n = this._cellProblems();
    return o`
      <div class="stage-inner">
        <gm-screen
          .src=${s}
          .size=${e}
          img-class="preview-image"
          alt="Preview of ${this._draft.name}"
          ?busy=${this._preview.loading || this._animation.loading}
        >
          <div class="overlay" role="listbox" aria-label="Slots" @keydown=${this._overlayKeys}>
            ${this._rects().map(([r, l, c, h], u) => {
      const p = R(this._draft, u), v = u === this._slot, y = n.get(u) ?? [], $ = vi(y);
      return o`<button
                class="slot-hit ${v ? "selected" : ""} ${p != null && p.type ? "" : "empty"} ${this._dragFrom !== null && this._dragFrom !== u ? "drop" : ""}"
                style="left:${r * 100}%;top:${l * 100}%;width:${c * 100}%;height:${h * 100}%"
                role="option"
                aria-selected=${v ? "true" : "false"}
                aria-label=${$ ? `${this._slotName(u)}, ${M(y.length, "problem")}` : this._slotName(u)}
                title=${$ ? y.map((k) => k.text).join(`
`) : d}
                tabindex=${v ? 0 : -1}
                draggable=${p != null && p.type ? "true" : "false"}
                @click=${() => this._select(u)}
                @dragstart=${(k) => {
        var Ae;
        this._dragFrom = u, (Ae = k.dataTransfer) == null || Ae.setData("text/plain", String(u));
      }}
                @dragend=${() => this._dragFrom = null}
                @dragover=${(k) => k.preventDefault()}
                @drop=${(k) => {
        k.preventDefault(), this._dragFrom !== null && this._dragFrom !== u && (this._edit(De(this._draft, this._dragFrom, u)), this._slot = u), this._dragFrom = null;
      }}
              >
                ${p != null && p.type ? d : o`<ha-svg-icon .path=${w.plus}></ha-svg-icon>`}
                ${$ ? o`<span class="slot-problem ${$}" aria-hidden="true"
                      ><ha-icon
                        .icon=${$ === "warning" ? "mdi:exclamation-thick" : "mdi:information-variant"}
                      ></ha-icon
                    ></span>` : d}
              </button>`;
    })}
          </div>
          ${this._renderAnimationState()}
          <div slot="empty" class="screen-empty">
            ${this._preview.error ? d : o`<ha-spinner size="s"></ha-spinner>`}
          </div>
        </gm-screen>
        ${this._renderAnimationAlerts()}
        <div class="stage-caption">
          ${a ? o`<p><strong>Pick a cell to add a widget.</strong></p>
                <p class="muted">An empty view shows a clock on the display.</p>` : o`<p class="muted">
                ${t ? "Tap" : "Click"} a cell to edit it${t ? "" : ", drag one onto another to swap"}.
              </p>`}
        </div>
        ${this._preview.error ? o`<ha-alert alert-type="error" title="Preview failed">
              ${this._preview.error}
              <ha-button slot="action" appearance="plain" size="s" @click=${() => this._queue.now(this._draft)}>Retry</ha-button>
            </ha-alert>` : d}
        ${i.length ? o`<ha-alert alert-type="warning">
              ${M(i.length, "widget")} ${i.length === 1 ? "doesn't" : "don't"} fit
              this layout and ${i.length === 1 ? "is" : "are"} hidden.
              <ha-button
                slot="action"
                appearance="plain"
                size="s"
                @click=${() => this._edit(Dt(this._draft, this._slotCount))}
                >Remove hidden widgets</ha-button
              >
            </ha-alert>` : d}
      </div>
    `;
  }
  _renderInspector() {
    const t = (e, i) => o`<button
      role="tab"
      class="reset tab ${this._tab === e ? "active" : ""}"
      aria-selected=${this._tab === e ? "true" : "false"}
      @click=${() => {
      this._tab = e, e === "view" && this._scheduleThemeTiles();
    }}
    >
      ${i}
    </button>`;
    return o`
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
    const t = R(this._draft, this._slot), e = t != null && t.type ? this.config.widget_types[t.type] : void 0;
    if (!(t != null && t.type) || !e || this._changingType) {
      const i = this._changingType ? void 0 : this._cellProblems().get(this._slot);
      return o`${this._renderProblems(i)}${this._renderPicker(t == null ? void 0 : t.type)}`;
    }
    return this._renderWidget(t, e);
  }
  _badge(t, e = 40) {
    const i = je[(t == null ? void 0 : t.category) ?? "custom"] ?? je.custom;
    return o`<span class="icon-badge" style="--size:${e}px;--badge-color:${i}"
      ><ha-icon .icon=${(t == null ? void 0 : t.icon) ?? "mdi:widgets"}></ha-icon
    ></span>`;
  }
  _renderPicker(t) {
    const e = Object.entries(this.config.widget_types), i = We.map((h) => ({
      category: h,
      items: e.filter(([, u]) => (u.category ?? "custom") === h)
    })).filter((h) => h.items.length), s = e.filter(([, h]) => h.category && !We.includes(h.category));
    s.length && i.push({ category: "custom", items: s });
    const [, , a, n] = this._rects()[this._slot] ?? [0, 0, 1, 1], [r, l] = [a * 240, n * 240], c = xi(lt(r, l));
    return o`
      <div class="picker-head">
        <div>
          <h3>${t ? "Change widget" : `Add a widget to slot ${this._slot + 1}`}</h3>
          <p class="muted">${t ? "The entity and label carry over." : "Pick what this cell shows."}</p>
        </div>
        ${t ? o`<ha-button appearance="plain" @click=${() => this._changingType = !1}>Cancel</ha-button>` : d}
      </div>
      ${i.map(
      (h) => o`<div class="group">
          <div class="group-title">${Ft[h.category] ?? "Other"}</div>
          <div class="tiles">
            ${h.items.map(
        ([u, p]) => o`<button
                class="reset tile focus-ring ${u === t ? "current" : ""}"
                aria-label=${p.name}
                @click=${() => this._pickType(u)}
              >
                ${this._renderTilePreview(u, p, r, l, c)}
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
  _renderTilePreview(t, e, i, s, a) {
    const n = $i(this.previews.url, this.previews.version, t, i, s), r = n && !this._brokenPreviews.has(n);
    return o`<span class="tile-preview">
      ${r ? o`<img
            src=${n}
            alt=""
            loading="lazy"
            style=${a ? `aspect-ratio:${a[0]}/${a[1]}` : ""}
            @error=${() => this._brokenPreviews = new Set(this._brokenPreviews).add(n)}
          />` : this._badge(e, 40)}
    </span>`;
  }
  _renderMiniMap() {
    const t = this._rects();
    return t.length < 2 ? d : o`<div class="position">
      <span class="caption">Position</span>
      <div class="minimap" role="group" aria-label="Move to slot">
        ${t.map(
      ([e, i, s, a], n) => o`<button
            class="reset mini ${n === this._slot ? "here" : ""}"
            style="left:${e * 100}%;top:${i * 100}%;width:${s * 100}%;height:${a * 100}%"
            aria-label=${n === this._slot ? `Slot ${n + 1} (here)` : `Move to slot ${n + 1}`}
            title=${n === this._slot ? "Here" : `Move to slot ${n + 1} (swaps)`}
            @click=${() => {
        n !== this._slot && (this._edit(De(this._draft, this._slot, n)), this._slot = n);
      }}
          ></button>`
    )}
      </div>
    </div>`;
  }
  _renderWidget(t, e) {
    var s;
    const i = this._slot;
    return o`
      <div class="widget-head">
        ${this._badge(e)}
        <div class="grow">
          <h3>${e.name}</h3>
          <p class="muted ellipsis">${e.description ?? ""}</p>
        </div>
        <ha-button appearance="plain" size="s" @click=${() => this._changingType = !0}>Change</ha-button>
        <gm-menu
          .items=${[{ key: "clear", label: "Clear slot", icon: "mdi:close-circle-outline", danger: !0 }]}
          @action=${() => this._edit(Rt(this._draft, i))}
        ></gm-menu>
      </div>
      ${this._renderProblems(this._cellProblems().get(i))}
      ${this._renderMiniMap()}
      ${e.needs_entity ? o`<ha-selector
            class="entity-field"
            .hass=${this.hass}
            .selector=${{ entity: e.entity_domains ? { domain: e.entity_domains } : {} }}
            .value=${t.entity_id ?? ""}
            .label=${"Entity"}
            .required=${!0}
            @value-changed=${(a) => this._edit(be(this._draft, i, { entity_id: a.detail.value || void 0 }))}
          ></ha-selector>` : d}
      ${e.uses_label === !1 ? d : o`<ha-input
            class="label-input"
            label="Label"
            hint="Optional. Supports templates."
            .value=${t.label ?? ""}
            @input=${(a) => this._edit(be(this._draft, i, { label: a.target.value }))}
          ></ha-input>`}
      ${(s = e.options) != null && s.length ? o`<gm-widget-options
            .hass=${this.hass}
            .schema=${e}
            .widget=${t}
            @option-change=${(a) => this._edit(Nt(this._draft, i, a.detail.key, a.detail.value))}
          ></gm-widget-options>` : d}
    `;
  }
  _renderViewTab() {
    const t = Object.entries(this.config.layout_types);
    return o`
      <div class="group">
        <div class="group-title">Layout</div>
        <div class="layout-tiles" role="radiogroup" aria-label="Layout">
          ${t.map(
      ([e, i]) => o`<button
              class="reset layout-tile focus-ring ${this._draft.layout === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.layout === e ? "true" : "false"}
              aria-label=${i.name}
              title="${i.name} · ${M(i.slots, "slot")}"
              @click=${() => this._setLayout(e)}
            >
              <svg viewBox="0 0 1 1" aria-hidden="true">
                ${i.rects.map(
        ([s, a, n, r]) => yt`<rect x=${s + 0.01} y=${a + 0.01} width=${Math.max(n - 0.02, 0.01)} height=${Math.max(r - 0.02, 0.01)} rx="0.04"></rect>`
      )}
              </svg>
              <span class="tile-name">${i.name}</span>
              <span class="tile-desc">${M(i.slots, "slot")}</span>
            </button>`
    )}
        </div>
      </div>
      <div class="group">
        <div class="group-title">Theme</div>
        <div class="theme-tiles" role="radiogroup" aria-label="Theme">
          ${Object.entries(this.config.themes).map(([e, i]) => {
      const s = this._themeTile(e);
      return o`<button
              class="reset theme-tile focus-ring ${this._draft.theme === e ? "current" : ""}"
              role="radio"
              aria-checked=${this._draft.theme === e ? "true" : "false"}
              aria-label=${i}
              @click=${() => this._edit({ ...this._draft, theme: e })}
            >
              ${s ? o`<img src=${s} alt="" />` : o`<span class="skeleton"></span>`}
              <span class="tile-name">${i}</span>
            </button>`;
    })}
        </div>
      </div>
    `;
  }
};
f.styles = [
  le,
  O`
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
    `
];
b([
  m({ attribute: !1 })
], f.prototype, "hass", 2);
b([
  m({ attribute: !1 })
], f.prototype, "config", 2);
b([
  m({ attribute: !1 })
], f.prototype, "api", 2);
b([
  m({ attribute: !1 })
], f.prototype, "view", 2);
b([
  m({ attribute: !1 })
], f.prototype, "devices", 2);
b([
  m({ attribute: !1 })
], f.prototype, "previews", 2);
b([
  g()
], f.prototype, "_draft", 2);
b([
  g()
], f.prototype, "_saved", 2);
b([
  g()
], f.prototype, "_slot", 2);
b([
  g()
], f.prototype, "_tab", 2);
b([
  g()
], f.prototype, "_changingType", 2);
b([
  g()
], f.prototype, "_brokenPreviews", 2);
b([
  g()
], f.prototype, "_saving", 2);
b([
  g()
], f.prototype, "_discardOpen", 2);
b([
  g()
], f.prototype, "_preview", 2);
b([
  g()
], f.prototype, "_animation", 2);
b([
  g()
], f.prototype, "_themeTiles", 2);
b([
  g()
], f.prototype, "_width", 2);
b([
  g()
], f.prototype, "_dragFrom", 2);
f = b([
  V("gm-view-editor")
], f);
var Li = Object.defineProperty, Ni = Object.getOwnPropertyDescriptor, x = (t, e, i, s) => {
  for (var a = s > 1 ? void 0 : s ? Ni(e, i) : e, n = t.length - 1, r; n >= 0; n--)
    (r = t[n]) && (a = (s ? r(e, i, a) : r(a)) || a);
  return s && a && Li(e, i, a), a;
};
const fe = (t) => JSON.stringify([t.layout, t.theme, t.widgets]), Ri = 3e4;
let _ = class extends C {
  constructor() {
    super(...arguments), this.narrow = !1, this._config = null, this._views = [], this._devices = [], this._loadError = null, this._editing = null, this._thumbs = /* @__PURE__ */ new Map(), this._failedThumbs = /* @__PURE__ */ new Set(), this._createOpen = !1, this._newName = "", this._creating = !1, this._createError = null, this._deleting = null, this._width = 1200, this._api = new Pt(() => this.hass), this._thumbKeys = /* @__PURE__ */ new Map(), this._watched = /* @__PURE__ */ new Map(), this._thumbsRefreshing = !1, this._resize = new ResizeObserver((t) => {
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
    super.connectedCallback(), window.addEventListener("beforeunload", this._warnBeforeUnload), document.addEventListener("visibilitychange", this._onVisible), this._resize.observe(this), this._stopMinute = it(() => this._refreshThumbs());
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
      for (const a of this._devices)
        for (const n of [(e = a.entities) == null ? void 0 : e.preview, (i = a.entities) == null ? void 0 : i.display]) {
          if (!n) continue;
          const r = this.hass.states[n];
          this._watched.has(n) && this._watched.get(n) !== r && (s = !0), this._watched.set(n, r);
        }
      s && this._refreshDevices();
    }
  }
  updated(t) {
    t.has("_devices") && this._syncRecheck();
  }
  /** Re-check devices/list periodically, only while a display isn't loaded. */
  _syncRecheck() {
    const t = this.isConnected && Wt(this._devices);
    t && !this._recheck ? this._recheck = setInterval(() => {
      document.visibilityState === "visible" && this._refreshDevices();
    }, Ri) : !t && this._recheck && (clearInterval(this._recheck), this._recheck = void 0);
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
      this._loadError = E(t);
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
    const t = this._views.filter((e) => this._thumbKeys.get(e.id) !== fe(e));
    for (const e of t) this._thumbKeys.set(e.id, fe(e));
    await ve(t, 3, async (e) => {
      try {
        const i = await this._api.render(e);
        if (this._thumbs = new Map(this._thumbs).set(e.id, _e(i.image)), this._failedThumbs.has(e.id)) {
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
    document.visibilityState !== "visible" || this._editing || this._thumbsRefreshing || (this._thumbsRefreshing = !0, ve([...this._views], 3, async (t) => {
      const e = fe(t);
      try {
        const i = await this._api.render(t);
        this._thumbKeys.get(t.id) === e && (this._thumbs = new Map(this._thumbs).set(t.id, _e(i.image)));
      } catch {
      }
    }).finally(() => this._thumbsRefreshing = !1));
  }
  // ---- view actions -------------------------------------------------------------------
  _openCreate() {
    this._newName = Bt(this._views), this._createError = null, this._createOpen = !0, this.updateComplete.then(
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
        this._createError = `Couldn't create the view: ${E(e)}`;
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
      this._notify(`Couldn't duplicate "${t.name}": ${E(e)}`);
    }
  }
  async _delete(t) {
    this._deleting = null;
    try {
      await this._api.deleteView(t.id), this._views = this._views.filter((e) => e.id !== t.id), this._notify(`Deleted "${t.name}"`), this._refreshDevices();
    } catch (e) {
      this._notify(`Couldn't delete "${t.name}": ${E(e)}`);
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
    return this._editing && this._config ? o`<gm-view-editor
        .hass=${this.hass}
        .config=${this._config}
        .api=${this._api}
        .view=${this._editing}
        .devices=${this._devices}
        .previews=${{
      url: String(((e = (t = this.panel) == null ? void 0 : t.config) == null ? void 0 : e.previews_url) ?? "/geekmagic_previews"),
      version: String(((s = (i = this.panel) == null ? void 0 : i.config) == null ? void 0 : s.previews_hash) ?? "dev")
    }}
        @saved=${(a) => this._onSaved(a.detail)}
        @leave=${() => this._editing = null}
      ></gm-view-editor>` : o`
      <div class="toolbar">
        <ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>
        <div class="title">GeekMagic</div>
      </div>
      <div class="content">${this._renderMain()}</div>
      ${this._config ? o`<ha-button class="fab" variant="brand" appearance="accent" size="l" @click=${this._openCreate}>
            <ha-svg-icon slot="start" .path=${w.plus}></ha-svg-icon>Add view
          </ha-button>` : d}
      ${this._renderCreateDialog()} ${this._renderDeleteDialog()}
    `;
  }
  _renderMain() {
    if (this._loadError)
      return o`<div class="page">
        <ha-alert alert-type="error" title="Couldn't load GeekMagic">
          ${this._loadError}
          <ha-button slot="action" appearance="plain" @click=${() => this._load()}>Retry</ha-button>
        </ha-alert>
      </div>`;
    if (!this._config)
      return o`<div class="loading"><ha-spinner></ha-spinner></div>`;
    const t = this._width < 700;
    return o`<div class="page ${t ? "narrow" : ""}">
      <section>
        <h2 class="section-title">
          ${this._devices.length === 1 ? "Display" : "Displays"}
          ${this._devices.length > 1 ? o`<span class="count">${this._devices.length}</span>` : d}
        </h2>
        ${this._devices.length ? o`<div class="devices">
              ${this._devices.map(
      (e) => o`<gm-device-card
                  .hass=${this.hass}
                  .api=${this._api}
                  .device=${e}
                  .views=${this._views}
                  .thumbs=${this._thumbs}
                  .narrow=${t}
                  @devices-changed=${() => this._refreshDevices()}
                  @edit-view=${(i) => {
        const s = this._views.find((a) => a.id === i.detail);
        s && (this._editing = s);
      }}
                ></gm-device-card>`
    )}
            </div>` : o`<ha-alert alert-type="info" title="No displays yet">
              Add your GeekMagic display in
              <a href="/config/integrations/integration/geekmagic">Settings → Devices &amp; services</a>,
              then pick the views it shows here.
            </ha-alert>`}
      </section>
      <section>
        <h2 class="section-title">Views <span class="count">${this._views.length}</span></h2>
        ${this._views.length ? o`<div class="views">${this._views.map((e) => this._renderViewCard(e))}</div>` : o`<div class="empty">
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
    return o`<ha-card outlined class="view-card" @click=${() => this._editing = t}>
      <button class="reset preview focus-ring" aria-label="Edit ${t.name}">
        ${e ? o`<img src=${e} alt="" />` : this._failedThumbs.has(t.id) ? o`<span class="thumb-failed"><ha-icon icon="mdi:image-broken-variant"></ha-icon></span>` : o`<span class="skeleton"></span>`}
      </button>
      <div class="view-info">
        <div class="grow">
          <h3 class="ellipsis">${t.name}</h3>
          <div class="meta ellipsis">${jt(this._config, t)}</div>
          <div class="meta ellipsis on ${i.length ? "assigned" : ""}">
            ${i.length ? o`<ha-icon icon="mdi:monitor"></ha-icon>${i.length === 1 ? i[0].name : M(i.length, "display")}` : "Not on any display"}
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
    if (!this._createOpen) return d;
    const t = () => {
      this._creating || (this._createOpen = !1);
    };
    return o`<gm-dialog open heading="New view" @cancel=${t}>
      <ha-input
        class="create-view-name"
        label="Name"
        .value=${this._newName}
        @input=${(e) => this._newName = e.target.value}
        @keydown=${(e) => {
      e.key === "Enter" && this._create();
    }}
      ></ha-input>
      ${this._createError ? o`<ha-alert alert-type="error">${this._createError}</ha-alert>` : d}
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
    if (!t) return d;
    const e = this._devicesShowing(t.id);
    return o`<gm-dialog open heading='Delete "${t.name}"?' @cancel=${() => this._deleting = null}>
      ${e.length ? o`It will be removed from the rotation of ${e.map((i) => i.name).join(", ")}. This can't be undone.` : "This can't be undone."}
      <ha-button slot="actions" appearance="plain" @click=${() => this._deleting = null}>Cancel</ha-button>
      <ha-button slot="actions" variant="danger" appearance="accent" @click=${() => this._delete(t)}>Delete</ha-button>
    </gm-dialog>`;
  }
};
_.styles = [
  le,
  O`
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
x([
  m({ attribute: !1 })
], _.prototype, "hass", 2);
x([
  m({ type: Boolean })
], _.prototype, "narrow", 2);
x([
  m({ attribute: !1 })
], _.prototype, "route", 2);
x([
  m({ attribute: !1 })
], _.prototype, "panel", 2);
x([
  g()
], _.prototype, "_config", 2);
x([
  g()
], _.prototype, "_views", 2);
x([
  g()
], _.prototype, "_devices", 2);
x([
  g()
], _.prototype, "_loadError", 2);
x([
  g()
], _.prototype, "_editing", 2);
x([
  g()
], _.prototype, "_thumbs", 2);
x([
  g()
], _.prototype, "_failedThumbs", 2);
x([
  g()
], _.prototype, "_createOpen", 2);
x([
  g()
], _.prototype, "_newName", 2);
x([
  g()
], _.prototype, "_creating", 2);
x([
  g()
], _.prototype, "_createError", 2);
x([
  g()
], _.prototype, "_deleting", 2);
x([
  g()
], _.prototype, "_width", 2);
_ = x([
  V("geekmagic-panel")
], _);
export {
  _ as GeekMagicPanel
};
