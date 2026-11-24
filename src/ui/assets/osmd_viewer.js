window.osmd = null;
window.scoreLoaded = false;
window.needsRenderOnVisible = false;
window.currentHorizontal = false;
window.currentZoom = 0.92;
window.followCursorEnabled = true;
window.lastTargetQL = 0.0;
window.currentCursorState = "target";
window.lastRenderedWidth = 0;
window.isRendering = false;
window.spatialNotes = [];
window.resizeTimer = null;

window.showLoading = function(titleTxt, subTxt) {
    const ov = document.getElementById("loading-overlay");
    if (!ov) return;
    document.getElementById("loading-title").innerText = titleTxt || "⏳ Nota Kağıdı Hesaplanıyor...";
    document.getElementById("loading-sub").innerText = subTxt || "Lütfen bekleyin...";
    ov.style.display = "flex";
};

window.hideLoading = function() {
    const ov = document.getElementById("loading-overlay");
    if (ov) ov.style.display = "none";
};

window.initOSMD = function() {
    if (window.osmd || typeof opensheetmusicdisplay === "undefined") return;
    const container = document.getElementById("osmd-container");
    window.osmd = new opensheetmusicdisplay.OpenSheetMusicDisplay(container, {
        autoResize: false, backend: "svg",
        drawTitle: true, drawSubtitle: false, drawComposer: true,
        drawCredits: false, drawPartNames: false, drawFingerings: true,
        renderSingleHorizontalStaffline: window.currentHorizontal,
        pageFormat: window.currentHorizontal ? "Endless" : undefined,
        followCursor: false,
        cursorsOptions: [{ type: 0, color: "#f59e0b", alpha: 0.65, follow: false }]
    });
    if (window.osmd && window.osmd.EngravingRules) {
        window.osmd.EngravingRules.RenderSingleHorizontalStaffline = window.currentHorizontal;
        window.osmd.EngravingRules.SheetMaximumWidth = window.currentHorizontal ? 50000000 : 32767;
    }
};

window.decodeBase64UTF8 = function(b64) {
    const binStr = atob(b64);
    const bytes = new Uint8Array(binStr.length);
    for (let i = 0; i < binStr.length; i++) bytes[i] = binStr.charCodeAt(i);
    return new TextDecoder("utf-8").decode(bytes);
};

window.abLoopState = { enabled: false, qlA: 0.0, qlB: 4.0, labelA: "A", labelB: "B" };
window.measureBounds = [];

window.buildSpatialNoteMap = function() {
    window.spatialNotes = [];
    window.measureBounds = [];
    if (!window.osmd || !window.osmd.graphic || !window.osmd.graphic.MeasureList) return;
    const mList = window.osmd.graphic.MeasureList;
    for (let m = 0; m < mList.length; m++) {
        const staves = mList[m];
        if (!staves || !staves.length) continue;
        let firstS = staves[0];
        let lastS = staves[staves.length - 1];
        let sysTop = 0.0, sysBottom = 10.0, measLeft = 0.0, measRight = 10.0;
        if (firstS && firstS.PositionAndShape && firstS.PositionAndShape.AbsolutePosition) {
            sysTop = firstS.PositionAndShape.AbsolutePosition.y + (firstS.PositionAndShape.BorderTop || -2.0);
            measLeft = firstS.PositionAndShape.AbsolutePosition.x + (firstS.PositionAndShape.BorderLeft || 0.0);
            measRight = firstS.PositionAndShape.AbsolutePosition.x + (firstS.PositionAndShape.BorderRight || 12.0);
        }
        if (lastS && lastS.PositionAndShape && lastS.PositionAndShape.AbsolutePosition) {
            sysBottom = lastS.PositionAndShape.AbsolutePosition.y + (lastS.PositionAndShape.BorderBottom || 6.0);
        }
        window.measureBounds[m] = { measureIdx: m, sysTop: sysTop, sysBottom: sysBottom, measLeft: measLeft, measRight: measRight };
        for (let s = 0; s < staves.length; s++) {
            const gMeasure = staves[s];
            if (!gMeasure || !gMeasure.staffEntries) continue;
            for (let e = 0; e < gMeasure.staffEntries.length; e++) {
                const se = gMeasure.staffEntries[e];
                if (!se || !se.PositionAndShape || !se.PositionAndShape.AbsolutePosition) continue;
                const absTs = (se.sourceStaffEntry && se.sourceStaffEntry.AbsoluteTimestamp)
                              ? se.sourceStaffEntry.AbsoluteTimestamp : null;
                if (!absTs) continue;
                window.spatialNotes.push({
                    ql: absTs.RealValue * 4.0,
                    x: se.PositionAndShape.AbsolutePosition.x,
                    y: se.PositionAndShape.AbsolutePosition.y,
                    measureIdx: m,
                    sysTop: sysTop,
                    sysBottom: sysBottom,
                    measLeft: measLeft,
                    measRight: measRight
                });
            }
        }
    }
};

window.drawABLoopOverlay = function() {
    const container = document.getElementById("osmd-container");
    if (!container) return;
    const oldEls = container.querySelectorAll(".ab-loop-marker");
    for (let i = 0; i < oldEls.length; i++) oldEls[i].remove();

    if (!window.abLoopState || !window.abLoopState.enabled || !window.scoreLoaded || !window.spatialNotes.length) return;
    const svgEl = container.querySelector("svg");
    if (!svgEl) return;

    const unitInPx = 10.0 * window.osmd.zoom;
    const offX = svgEl.offsetLeft || 0;
    const offY = svgEl.offsetTop || 0;

    let qlA = Math.min(window.abLoopState.qlA, window.abLoopState.qlB);
    let qlB = Math.max(window.abLoopState.qlA, window.abLoopState.qlB);

    let startEntry = null, endEntry = null;
    let bestDistA = Infinity, bestDistB = Infinity;
    for (let i = 0; i < window.spatialNotes.length; i++) {
        const sn = window.spatialNotes[i];
        const da = Math.abs(sn.ql - qlA);
        const db = Math.abs(sn.ql - qlB);
        if (da < bestDistA || (Math.abs(da - bestDistA) < 0.01 && (!startEntry || sn.x < startEntry.x))) {
            bestDistA = da;
            startEntry = sn;
        }
        if (db < bestDistB || (Math.abs(db - bestDistB) < 0.01 && (!endEntry || sn.x > endEntry.x))) {
            bestDistB = db;
            endEntry = sn;
        }
    }
    if (!startEntry || !endEntry) return;

    const mStart = Math.min(startEntry.measureIdx, endEntry.measureIdx);
    const mEnd = Math.max(startEntry.measureIdx, endEntry.measureIdx);

    let rows = [];
    for (let m = mStart; m <= mEnd; m++) {
        const mb = window.measureBounds[m];
        if (!mb) continue;
        if (!rows.length || (!window.currentHorizontal && Math.abs(mb.sysTop - rows[rows.length - 1].sysTop) > 4.0)) {
            rows.push({
                mFirst: m, mLast: m,
                sysTop: mb.sysTop, sysBottom: mb.sysBottom,
                leftU: mb.measLeft, rightU: mb.measRight
            });
        } else {
            let r = rows[rows.length - 1];
            r.mLast = m;
            r.sysTop = Math.min(r.sysTop, mb.sysTop);
            r.sysBottom = Math.max(r.sysBottom, mb.sysBottom);
            r.leftU = Math.min(r.leftU, mb.measLeft);
            r.rightU = Math.max(r.rightU, mb.measRight);
        }
    }

    const xStartU = Math.max(startEntry.measLeft, startEntry.x - 1.2);
    const xEndU = Math.min(endEntry.measRight, endEntry.x + 2.4);

    for (let rIdx = 0; rIdx < rows.length; rIdx++) {
        const row = rows[rIdx];
        const rLeftU = (rIdx === 0) ? xStartU : row.leftU;
        const rRightU = (rIdx === rows.length - 1) ? Math.max(rLeftU + 1.5, xEndU) : row.rightU;
        const topU = row.sysTop - 1.0;
        const heightU = Math.max(6.0, (row.sysBottom - row.sysTop) + 2.0);

        const regDiv = document.createElement("div");
        regDiv.className = "ab-loop-marker ab-loop-region";
        regDiv.style.left = (offX + rLeftU * unitInPx) + "px";
        regDiv.style.top = (offY + topU * unitInPx) + "px";
        regDiv.style.width = Math.max(6, (rRightU - rLeftU) * unitInPx) + "px";
        regDiv.style.height = (heightU * unitInPx) + "px";
        container.appendChild(regDiv);
    }

    const aTopU = startEntry.sysTop - 1.2;
    const aHeightU = Math.max(6.0, (startEntry.sysBottom - startEntry.sysTop) + 2.4);
    const lineA = document.createElement("div");
    lineA.className = "ab-loop-marker ab-loop-line-a";
    lineA.style.left = (offX + xStartU * unitInPx) + "px";
    lineA.style.top = (offY + aTopU * unitInPx) + "px";
    lineA.style.height = (aHeightU * unitInPx) + "px";
    const badgeA = document.createElement("span");
    badgeA.className = "ab-loop-badge-a";
    badgeA.innerText = window.abLoopState.labelA || "A";
    lineA.appendChild(badgeA);
    container.appendChild(lineA);

    const bTopU = endEntry.sysTop - 1.2;
    const bHeightU = Math.max(6.0, (endEntry.sysBottom - endEntry.sysTop) + 2.4);
    const lineB = document.createElement("div");
    lineB.className = "ab-loop-marker ab-loop-line-b";
    lineB.style.left = (offX + xEndU * unitInPx) + "px";
    lineB.style.top = (offY + bTopU * unitInPx) + "px";
    lineB.style.height = (bHeightU * unitInPx) + "px";
    const badgeB = document.createElement("span");
    badgeB.className = "ab-loop-badge-b";
    badgeB.innerText = window.abLoopState.labelB || "B";
    lineB.appendChild(badgeB);
    container.appendChild(lineB);
};

window.setABLoopHighlight = function(enabled, qlA, qlB, labelA, labelB) {
    window.abLoopState = {
        enabled: Boolean(enabled),
        qlA: Number(qlA) || 0.0,
        qlB: Number(qlB) || 0.0,
        labelA: String(labelA || "A"),
        labelB: String(labelB || "B")
    };
    window.drawABLoopOverlay();
};

window.performSafeRender = function() {
    if (!window.osmd || !window.scoreLoaded || window.isRendering) return;
    const container = document.getElementById("osmd-container");
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    if (!container || viewW < 60) {
        window.needsRenderOnVisible = true;
        window.hideLoading();
        return;
    }
    window.isRendering = true;
    window.needsRenderOnVisible = false;
    window.lastRenderedWidth = viewW;
    if (window.currentHorizontal) {
        container.classList.add("horizontal-strip");
        window.osmd.setOptions({ renderSingleHorizontalStaffline: true, pageFormat: "Endless" });
        if (window.osmd.EngravingRules) {
            window.osmd.EngravingRules.RenderSingleHorizontalStaffline = true;
            window.osmd.EngravingRules.SheetMaximumWidth = 50000000;
        }
    } else {
        container.classList.remove("horizontal-strip");
        window.osmd.setOptions({ renderSingleHorizontalStaffline: false, pageFormat: undefined });
        if (window.osmd.EngravingRules) {
            window.osmd.EngravingRules.RenderSingleHorizontalStaffline = false;
            window.osmd.EngravingRules.SheetMaximumWidth = 32767;
        }
    }
    try {
        window.osmd.zoom = window.currentZoom;
        window.osmd.render();
        window.buildSpatialNoteMap();
        window.drawABLoopOverlay();
        window.moveCursorToQL(window.lastTargetQL, window.currentCursorState, true);
    } catch (e) {
        console.error("OSMD render hatası:", e);
    } finally {
        window.isRendering = false;
        window.hideLoading();
    }
};

window.runRenderWithOverlay = function(msgTitle, msgSub, prepFn) {
    window.showLoading(msgTitle, msgSub);
    requestAnimationFrame(function() {
        setTimeout(function() {
            if (prepFn) prepFn();
            window.performSafeRender();
        }, 40);
    });
};

window.checkDeferredRender = function() {
    if (window.isRendering) return;
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    if (viewW >= 60) {
        if (window.needsRenderOnVisible || (!window.currentHorizontal && Math.abs(viewW - window.lastRenderedWidth) > 45)) {
            window.performSafeRender();
        }
    }
};

window.addEventListener("resize", function() {
    if (window.resizeTimer) clearTimeout(window.resizeTimer);
    window.resizeTimer = setTimeout(function() {
        requestAnimationFrame(window.checkDeferredRender);
    }, 150);
});

document.addEventListener("DOMContentLoaded", function() {
    const container = document.getElementById("osmd-container");
    if (!container) return;
    container.addEventListener("click", function(ev) {
        if (!window.osmd || !window.scoreLoaded || !window.spatialNotes.length) return;
        const svgEl = container.querySelector("svg");
        const refRect = svgEl ? svgEl.getBoundingClientRect() : container.getBoundingClientRect();
        const unitInPx = 10.0 * window.osmd.zoom;
        const clickX = (ev.clientX - refRect.left) / unitInPx;
        const clickY = (ev.clientY - refRect.top) / unitInPx;

        let bestQL = 0.0, bestScore = Infinity;
        for (let i = 0; i < window.spatialNotes.length; i++) {
            const item = window.spatialNotes[i];
            const dx = Math.abs(clickX - item.x), dy = Math.abs(clickY - item.y);
            const score = window.currentHorizontal ? (dx + dy * 0.25) : (dx + dy * 4.5);
            if (score < bestScore) { bestScore = score; bestQL = item.ql; }
        }
        if (bestScore < Infinity) {
            window.seekLockUntil = performance.now() + 260;
            window.moveCursorToQL(bestQL, window.currentCursorState, false, true);
            document.title = "OSMD_SEEK:" + bestQL.toFixed(4) + ":" + Date.now();
        }
    });
});

window.loadScoreBase64 = function(b64Xml, titleb64) {
    window.initOSMD();
    const banner = document.getElementById("status-banner");
    const titleText = titleb64 ? window.decodeBase64UTF8(titleb64) : "Nota Kağıdı";
    if (!window.osmd) return;
    window.showLoading("⏳ Nota Kağıdı Yükleniyor: " + titleText, "Notalar yerleştiriliyor...");
    requestAnimationFrame(function() {
        setTimeout(function() {
            try {
                const xmlStr = window.decodeBase64UTF8(b64Xml);
                window.osmd.load(xmlStr).then(function() {
                    window.scoreLoaded = true;
                    window.lastTargetQL = 0.0;
                    window.currentCursorState = "target";
                    banner.innerText = "🎼 " + titleText + "  |  💡 İpucu: İstediğiniz notaya tıklayarak oradan başlatabilir / sıçrayabilirsiniz";
                    window.performSafeRender();
                }).catch(function(err) {
                    window.hideLoading();
                    banner.innerText = "❌ Notasyon Hatası: " + err;
                    console.error("OSMD yükleme hatası:", err);
                    document.title = "OSMD_ERROR:" + encodeURIComponent(String(err));
                });
            } catch (e) {
                window.hideLoading();
                console.error("OSMD XML parse hatası:", e);
                document.title = "OSMD_ERROR:" + encodeURIComponent(String(e));
            }
        }, 30);
    });
};

window.setLayoutMode = function(isHorizontal) {
    window.currentHorizontal = Boolean(isHorizontal);
    if (!window.osmd || !window.scoreLoaded) return;
    window.runRenderWithOverlay(
        "⏳ Görünüm Değiştiriliyor...",
        "Oynatma duraklatıldı, nota düzeni yeniden hesaplanıyor...",
        function() { window.osmd.setOptions({ renderSingleHorizontalStaffline: window.currentHorizontal }); }
    );
};

window.setZoomLevel = function(z) {
    window.currentZoom = z;
    if (!window.osmd || !window.scoreLoaded) return;
    window.runRenderWithOverlay("⏳ Büyüklük Ayarlanıyor: %" + Math.round(z * 100), "Porteler yeniden ölçekleniyor...", null);
};

window.setFollowCursor = function(enabled) {
    window.followCursorEnabled = Boolean(enabled);
    if (window.followCursorEnabled) window.scrollToCursor(true);
};

window.scrollToCursor = function(forceCenter) {
    if (!window.followCursorEnabled && !forceCenter) return;
    if (!window.osmd || !window.osmd.cursor || !window.osmd.cursor.cursorElement) return;
    const cEl = window.osmd.cursor.cursorElement;
    if (!cEl || cEl.style.display === "none") return;

    const scroller = document.scrollingElement || document.documentElement;
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    const viewH = window.innerHeight || document.documentElement.clientHeight;
    const rect = cEl.getBoundingClientRect();

    let curLeft = rect.left, curTop = rect.top;
    if (rect.width === 0 && rect.height === 0) {
        const cRect = document.getElementById("osmd-container").getBoundingClientRect();
        curLeft = cRect.left + (parseFloat(cEl.style.left) || 0);
        curTop = cRect.top + (parseFloat(cEl.style.top) || 0);
    }

    if (window.currentHorizontal) {
        if (forceCenter || curLeft < viewW * 0.12 || curLeft > viewW * 0.62) {
            scroller.scrollLeft = Math.max(0, scroller.scrollLeft + (curLeft - viewW * 0.28));
        }
        if (curTop < 35 || curTop > viewH - 45) {
            scroller.scrollTop = Math.max(0, scroller.scrollTop + (curTop - viewH * 0.28));
        }
    } else {
        if (forceCenter || curTop < 55 || curTop > viewH - 65) {
            scroller.scrollTop = Math.max(0, scroller.scrollTop + (curTop - viewH * 0.30));
        }
        if (scroller.scrollLeft > 0 && curLeft < viewW * 0.85) scroller.scrollLeft = 0;
    }
};

window.setCursorColor = function(state) {
    window.currentCursorState = state || "target";
    if (!window.osmd || !window.osmd.cursor) return;
    let hexCol = "#f59e0b";
    if (state === "correct") hexCol = "#06d6a0";
    else if (state === "wrong") hexCol = "#ef476f";
    else if (state === "flowing") hexCol = "#3a86ff";
    try {
        window.osmd.cursor.cursorOptions = { type: 0, color: hexCol, alpha: 0.68, follow: false };
        if (typeof window.osmd.cursor.update === "function") window.osmd.cursor.update();
    } catch (e) {}
};

window.seekLockUntil = 0;
window.moveCursorToQL = function(targetQL, state, forceReset, isUserSeek) {
    if (!isUserSeek && !forceReset && performance.now() < window.seekLockUntil) {
        return;
    }
    if (forceReset || isUserSeek) {
        window.seekLockUntil = performance.now() + 180;
    }
    window.lastTargetQL = Math.max(0.0, Number(targetQL) || 0.0);
    window.currentCursorState = state || "target";
    if (!window.osmd || !window.osmd.cursor || !window.scoreLoaded || window.isRendering) return;
    if (window.needsRenderOnVisible) {
        window.checkDeferredRender();
        if (window.needsRenderOnVisible) return;
    }
    const cursor = window.osmd.cursor;
    if (cursor.hidden) cursor.show();
    if (window.lastTargetQL <= 0.001) {
        cursor.reset();
        window.setCursorColor(window.currentCursorState);
        window.scrollToCursor(Boolean(isUserSeek || forceReset));
        return;
    }
    let iter = cursor.iterator;
    if (!iter || !iter.currentTimeStamp) {
        cursor.resetIterator ? cursor.resetIterator() : cursor.reset();
        iter = cursor.iterator;
    }
    let currQL = (iter && iter.currentTimeStamp) ? (iter.currentTimeStamp.RealValue * 4.0) : 0.0;
    if (currQL > window.lastTargetQL + 0.03 || iter.EndReached) {
        if (typeof cursor.resetIterator === "function") {
            cursor.resetIterator();
        } else {
            cursor.reset();
        }
        iter = cursor.iterator;
    }
    let guard = 0;
    while (iter && !iter.EndReached && guard < 25000) {
        if (iter.currentTimeStamp.RealValue * 4.0 >= window.lastTargetQL - 0.025) break;
        if (typeof iter.moveToNext === "function") {
            iter.moveToNext();
        } else {
            cursor.next();
        }
        guard++;
    }
    window.setCursorColor(window.currentCursorState);
    if (typeof cursor.update === "function") {
        cursor.update();
    }
    window.scrollToCursor(Boolean(isUserSeek));
};
