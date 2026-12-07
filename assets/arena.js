/* CARISSUE VS ARENA - Unified Voting, 1080x1080 Canvas Share Card, Share Bonus (+1 Vote) & Highlighter */
(function () {
    const MATCH_META = {
        bigmatch_5series_vs_eclass: {
            slug: "bmw-g60-vs-benz-w214",
            category: "비즈니스 세단 라이벌",
            a: { name: "BMW 5시리즈(G60)", short: "BMW 5시리즈", persona: "당신은 '날카로운 주행감'을 택한 오너 드라이버!" },
            b: { name: "벤츠 E클래스(W214)", short: "벤츠 E클래스", persona: "당신은 '압도적 럭셔리 하차감'을 택한 품격파!" },
            reviewUrl: "/review/bmw-g60-vs-benz-w214.html"
        },
        rival_sorento_vs_santafe: {
            slug: "sorento-mq4-vs-santafe-mx5",
            category: "국산 패밀리 SUV 대전",
            a: { name: "쏘렌토(MQ4)", short: "쏘렌토 하이브리드", persona: "당신은 '완성형 밸런스'를 중시하는 실속 패밀리파!" },
            b: { name: "싼타페(MX5)", short: "싼타페 하이브리드", persona: "당신은 '압도적 실내 공간과 차박'을 택한 아웃도어파!" },
            reviewUrl: "/review/sorento-mq4-vs-santafe-mx5.html"
        },
        rival_grandeur_vs_k8: {
            slug: "grandeur-gn7-vs-k8-gl3",
            category: "국산 준대형 세단 대전",
            a: { name: "현대 그랜저(GN7)", short: "현대 그랜저", persona: "당신은 '중후한 플래그십 존재감'을 택한 정통파!" },
            b: { name: "기아 K8(GL3)", short: "기아 K8", persona: "당신은 '세련된 패스트백 감성'을 택한 트렌드세터!" },
            reviewUrl: "/review/grandeur-gn7-vs-k8-gl3.html"
        },
        rival_gv70_vs_glc: {
            slug: "gv70-vs-glc-x254",
            category: "프리미엄 중형 SUV 대전",
            a: { name: "제네시스 GV70", short: "제네시스 GV70", persona: "당신은 '풀옵션 가성비와 최강 AS'를 택한 스마트 오너!" },
            b: { name: "벤츠 GLC", short: "벤츠 GLC", persona: "당신은 '삼각별 프리미엄 감성'을 택한 럭셔리 SUV파!" },
            reviewUrl: "/review/gv70-vs-glc-x254.html"
        },
        rival_ioniq5_vs_modely: {
            slug: "ioniq5-vs-modely",
            category: "전기 SUV 패권 대전",
            a: { name: "현대 아이오닉5", short: "현대 아이오닉5", persona: "당신은 '800V 초급속 충전과 승차감'을 택한 실용 전기차파!" },
            b: { name: "테슬라 모델Y", short: "테슬라 모델Y", persona: "당신은 '압도적 소프트웨어와 슈퍼차저'를 택한 테크 리더!" },
            reviewUrl: "/review/ioniq5-vs-modely.html"
        }
    };

    const imageCache = {};

    function loadImageCached(src, onReady) {
        if (!src) return null;
        let entry = imageCache[src];
        if (!entry) {
            const img = new Image();
            entry = { img: img, loaded: false, failed: false, callbacks: [] };
            imageCache[src] = entry;
            img.onload = function () {
                entry.loaded = true;
                entry.callbacks.splice(0).forEach(function (cb) { cb(img); });
            };
            img.onerror = function () {
                entry.failed = true;
                entry.callbacks.splice(0);
            };
            img.src = src;
        }
        if (entry.loaded) {
            return entry.img;
        }
        if (!entry.failed && typeof onReady === "function") {
            entry.callbacks.push(onReady);
        }
        return null;
    }

    function showToast(msg) {
        let toast = document.getElementById("arenaToast");
        if (!toast) {
            toast = document.createElement("div");
            toast.id = "arenaToast";
            toast.className = "arena-toast";
            document.body.appendChild(toast);
        }
        toast.textContent = msg;
        toast.classList.add("show");
        clearTimeout(toast._timer);
        toast._timer = setTimeout(function () {
            toast.classList.remove("show");
        }, 3000);
    }

    function copyTextToClipboard(text, onSuccess) {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(function () {
                if (typeof onSuccess === "function") onSuccess();
            }).catch(function () {
                fallbackCopy(text, onSuccess);
            });
        } else {
            fallbackCopy(text, onSuccess);
        }
    }

    function fallbackCopy(text, onSuccess) {
        try {
            const ta = document.createElement("textarea");
            ta.value = text;
            ta.setAttribute("readonly", "");
            ta.style.position = "fixed";
            ta.style.opacity = "0";
            document.body.appendChild(ta);
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
            if (typeof onSuccess === "function") onSuccess();
        } catch (e) {
            window.prompt("아래 공유 문구를 복사하세요:", text);
        }
    }

    function readMatchState(matchId, initA, initB) {
        const storageKey = "carissue_arena_" + matchId;
        const state = {
            a: initA,
            b: initB,
            voted: null,
            lastChoice: null,
            votedAt: 0,
            bonusGranted: false,
            bonusUsed: false
        };
        try {
            const saved = JSON.parse(localStorage.getItem(storageKey));
            if (saved && typeof saved.a === "number" && typeof saved.b === "number") {
                state.a = saved.a;
                state.b = saved.b;
                state.voted = saved.voted || null;
                state.lastChoice = saved.lastChoice || saved.voted || null;
                state.votedAt = saved.votedAt || 0;
                state.bonusUsed = Boolean(saved.bonusUsed);
                state.bonusGranted = Boolean(saved.bonusGranted || saved.bonusUsed);
            }
        } catch (e) {}
        return state;
    }

    function saveMatchState(matchId, state) {
        const storageKey = "carissue_arena_" + matchId;
        try {
            localStorage.setItem(storageKey, JSON.stringify(state));
        } catch (e) {}
        window.dispatchEvent(new CustomEvent("carissue:voteUpdated", { detail: { matchId: matchId } }));
    }

    function calcPcts(state) {
        const total = (state.a || 0) + (state.b || 0);
        const pctA = total > 0 ? Math.round((state.a / total) * 100) : 50;
        return { pctA: pctA, pctB: 100 - pctA, total: total };
    }

    function buildViralShareText(meta, pctA, pctB, shareUrl) {
        const gap = Math.abs(pctA - pctB);
        let tension = "초접전!";
        if (gap > 12) {
            tension = pctA > pctB ? (meta.a.short + " 압도적 우세!") : (meta.b.short + " 압도적 우세!");
        } else if (gap > 6) {
            tension = pctA > pctB ? (meta.a.short + " 리드 중!") : (meta.b.short + " 리드 중!");
        }
        return "[CARISSUE 라이벌 투표] " + meta.a.short + " vs " + meta.b.short +
            ", 현재 " + pctA + "% vs " + pctB + "% " + tension +
            " 당신의 선택은? 👉 " + shareUrl;
    }

    function fitFontSize(ctx, text, maxWidth, startSize, minSize, weight) {
        let size = startSize;
        while (size > minSize) {
            ctx.font = (weight || "900") + " " + size + "px Pretendard, 'Malgun Gothic', sans-serif";
            if (ctx.measureText(text).width <= maxWidth) break;
            size -= 2;
        }
        return size;
    }

    function drawCoverImage(ctx, img, x, y, w, h) {
        const imgRatio = img.naturalWidth / img.naturalHeight;
        const boxRatio = w / h;
        let sx = 0, sy = 0, sw = img.naturalWidth, sh = img.naturalHeight;
        if (imgRatio > boxRatio) {
            sw = img.naturalHeight * boxRatio;
            sx = (img.naturalWidth - sw) / 2;
        } else {
            sh = img.naturalWidth / boxRatio;
            sy = (img.naturalHeight - sh) / 2;
        }
        ctx.drawImage(img, sx, sy, sw, sh, x, y, w, h);
    }

    function renderResultCardCanvas(canvas, payload) {
        if (!canvas) return;
        const ctx = canvas.getContext("2d");
        if (!ctx) return;

        const W = 1080;
        const H = 1080;
        if (canvas.width !== W) canvas.width = W;
        if (canvas.height !== H) canvas.height = H;

        const meta = payload.meta;
        const choice = payload.choice || "a";
        const pctA = payload.pctA;
        const pctB = payload.pctB;
        const total = payload.total;
        const bonusUsed = Boolean(payload.bonusUsed);
        const pickedCar = choice === "a" ? meta.a : meta.b;

        const seq = (canvas._renderSeq || 0) + 1;
        canvas._renderSeq = seq;

        const redraw = function () {
            if (canvas._renderSeq === seq) {
                renderResultCardCanvas(canvas, payload);
            }
        };

        // 1. Outer deep black editorial frame + halftone dots
        ctx.fillStyle = "#111111";
        ctx.fillRect(0, 0, W, H);

        ctx.fillStyle = "rgba(255, 255, 255, 0.06)";
        for (let gy = 20; gy < H; gy += 28) {
            for (let gx = 20; gx < W; gx += 28) {
                ctx.beginPath();
                ctx.arc(gx, gy, 2.2, 0, Math.PI * 2);
                ctx.fill();
            }
        }

        // Yellow outer accent border
        ctx.strokeStyle = "#FFD400";
        ctx.lineWidth = 6;
        ctx.strokeRect(24, 24, W - 48, H - 48);

        // 2. Main comic paper card container
        const cx = 48, cy = 48, cw = W - 96, ch = H - 96;
        ctx.fillStyle = "#E23636";
        ctx.fillRect(cx + 10, cy + 10, cw, ch);
        ctx.fillStyle = "#F6F4EF";
        ctx.fillRect(cx, cy, cw, ch);

        // Subtle paper halftone dots inside card
        ctx.fillStyle = "rgba(17, 17, 17, 0.045)";
        for (let py = cy + 170; py < cy + ch - 84; py += 22) {
            for (let px = cx + 18; px < cx + cw - 18; px += 22) {
                ctx.beginPath();
                ctx.arc(px, py, 1.8, 0, Math.PI * 2);
                ctx.fill();
            }
        }

        // 3. Top Header Bar with CARISSUE Graphic Logo
        const headerH = 152;
        ctx.fillStyle = "#111111";
        ctx.fillRect(cx, cy, cw, headerH);
        ctx.fillStyle = "#E23636";
        ctx.fillRect(cx, cy + headerH - 8, cw, 8);

        const logoImg = loadImageCached("/assets/logo.png?v=4", redraw);
        if (logoImg && logoImg.naturalWidth > 0) {
            const targetH = 92;
            const targetW = (logoImg.naturalWidth / logoImg.naturalHeight) * targetH;
            ctx.drawImage(logoImg, cx + 34, cy + Math.round((headerH - 8 - targetH) / 2), targetW, targetH);
        } else {
            ctx.fillStyle = "#FFFFFF";
            ctx.font = "900 54px Pretendard, 'Malgun Gothic', sans-serif";
            ctx.textAlign = "left";
            ctx.textBaseline = "middle";
            ctx.fillText("CAR", cx + 38, cy + 72);
            const carW = ctx.measureText("CAR").width;
            ctx.fillStyle = "#E23636";
            ctx.fillText("ISSUE", cx + 38 + carW, cy + 72);
        }

        // Top-right badge: LIVE VOTE CERTIFICATE
        const certW = 296, certH = 48;
        const certX = cx + cw - certW - 34;
        const certY = cy + 48;
        ctx.fillStyle = "#FFD400";
        ctx.fillRect(certX, certY, certW, certH);
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 3;
        ctx.strokeRect(certX, certY, certW, certH);
        ctx.fillStyle = "#111111";
        ctx.font = "900 22px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("VS ARENA · 투표 인증서", certX + certW / 2, certY + certH / 2 + 1);

        // 4. Category pill & Matchup Headline
        const catText = meta.category || "역대급 라이벌 투표전";
        ctx.font = "900 24px Pretendard, 'Malgun Gothic', sans-serif";
        const catW = Math.min(ctx.measureText(catText).width + 44, cw - 80);
        const catX = W / 2 - catW / 2;
        const catY = cy + 178;
        ctx.fillStyle = "#111111";
        ctx.fillRect(catX + 5, catY + 5, catW, 44);
        ctx.fillStyle = "#E23636";
        ctx.fillRect(catX, catY, catW, 44);
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 3.5;
        ctx.strokeRect(catX, catY, catW, 44);
        ctx.fillStyle = "#FFFFFF";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(catText, W / 2, catY + 23);

        // Matchup Title: Car A VS Car B
        const fullTitle = meta.a.short + "  VS  " + meta.b.short;
        const titleSize = fitFontSize(ctx, fullTitle, cw - 84, 48, 30, "900");
        ctx.font = "900 " + titleSize + "px Pretendard, 'Malgun Gothic', sans-serif";
        const wA = ctx.measureText(meta.a.short).width;
        const wVS = ctx.measureText("  VS  ").width;
        const wB = ctx.measureText(meta.b.short).width;
        const startTitleX = W / 2 - (wA + wVS + wB) / 2;
        const titleY = cy + 264;
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillStyle = "#111111";
        ctx.fillText(meta.a.short, startTitleX, titleY);
        ctx.fillStyle = "#E23636";
        ctx.fillText("  VS  ", startTitleX + wA, titleY);
        ctx.fillStyle = "#111111";
        ctx.fillText(meta.b.short, startTitleX + wA + wVS, titleY);

        // 5. Matchup Comic Poster Visual Stage
        const stageX = cx + 44;
        const stageY = cy + 308;
        const stageW = cw - 88;
        const stageH = 232;

        ctx.fillStyle = "#111111";
        ctx.fillRect(stageX + 7, stageY + 7, stageW, stageH);

        const posterSrc = meta.slug ? ("/assets/vs/" + meta.slug + ".jpg?v=2") : "";
        const posterImg = posterSrc ? loadImageCached(posterSrc, redraw) : null;
        if (posterImg && posterImg.naturalWidth > 0) {
            ctx.save();
            ctx.beginPath();
            ctx.rect(stageX, stageY, stageW, stageH);
            ctx.clip();
            drawCoverImage(ctx, posterImg, stageX, stageY, stageW, stageH);
            ctx.fillStyle = "rgba(17, 17, 17, 0.16)";
            ctx.fillRect(stageX, stageY, stageW, stageH);
            ctx.restore();
        } else {
            // Fallback split stage
            ctx.fillStyle = "#E23636";
            ctx.fillRect(stageX, stageY, stageW / 2, stageH);
            ctx.fillStyle = "#222222";
            ctx.fillRect(stageX + stageW / 2, stageY, stageW / 2, stageH);
        }

        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 5;
        ctx.strokeRect(stageX, stageY, stageW, stageH);

        // Center tilted VS! badge on stage
        ctx.save();
        ctx.translate(stageX + stageW / 2, stageY + stageH / 2);
        ctx.rotate(-0.14);
        ctx.fillStyle = "#111111";
        ctx.fillRect(-44, -26, 94, 58);
        ctx.fillStyle = "#E23636";
        ctx.fillRect(-48, -30, 94, 58);
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 4;
        ctx.strokeRect(-48, -30, 94, 58);
        ctx.fillStyle = "#FFD400";
        ctx.font = "900 34px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("VS!", -1, 0);
        ctx.restore();

        // 6. User's Chosen Vehicle Badge Banner
        const pickX = cx + 44;
        const pickY = cy + 566;
        const pickW = cw - 88;
        const pickH = 88;
        ctx.fillStyle = "#111111";
        ctx.fillRect(pickX + 7, pickY + 7, pickW, pickH);
        ctx.fillStyle = "#FFD400";
        ctx.fillRect(pickX, pickY, pickW, pickH);
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 5;
        ctx.strokeRect(pickX, pickY, pickW, pickH);

        // MY PICK stamp pill inside banner
        const pillX = pickX + 20, pillY = pickY + 18, pillW = 174, pillH = 52;
        ctx.fillStyle = "#E23636";
        ctx.fillRect(pillX, pillY, pillW, pillH);
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 3.5;
        ctx.strokeRect(pillX, pillY, pillW, pillH);
        ctx.fillStyle = "#FFFFFF";
        ctx.font = "900 24px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("✓ MY PICK", pillX + pillW / 2, pillY + pillH / 2 + 1);

        // Picked vehicle name
        const pickLabel = pickedCar.name + (bonusUsed ? " (+1 보너스)" : "");
        const pickFontSize = fitFontSize(ctx, pickLabel, pickW - 236, 36, 24, "900");
        ctx.fillStyle = "#111111";
        ctx.font = "900 " + pickFontSize + "px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(pickLabel, pillX + pillW + 24, pickY + pickH / 2 + 1);

        // 7. Real-Time Vote Percentage Bar Graph
        const barX = cx + 44;
        const barW = cw - 88;
        const statY = cy + 716;

        // Left side name + pct
        ctx.textAlign = "left";
        ctx.textBaseline = "alphabetic";
        ctx.fillStyle = "#E23636";
        const nameASize = fitFontSize(ctx, meta.a.short + (choice === "a" ? " ★" : ""), barW * 0.48, 28, 20, "900");
        ctx.font = "900 " + nameASize + "px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.fillText(meta.a.short + (choice === "a" ? " ★" : ""), barX, statY - 12);

        ctx.font = "900 58px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.fillText(pctA + "%", barX, statY + 46);

        // Right side name + pct
        ctx.textAlign = "right";
        ctx.fillStyle = "#111111";
        const nameBSize = fitFontSize(ctx, (choice === "b" ? "★ " : "") + meta.b.short, barW * 0.48, 28, 20, "900");
        ctx.font = "900 " + nameBSize + "px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.fillText((choice === "b" ? "★ " : "") + meta.b.short, barX + barW, statY - 12);

        ctx.font = "900 58px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.fillText(pctB + "%", barX + barW, statY + 46);

        // Dual progress bar
        const gaugeY = cy + 780;
        const gaugeH = 56;
        const splitX = barX + Math.round((barW * pctA) / 100);

        ctx.fillStyle = "#111111";
        ctx.fillRect(barX + 6, gaugeY + 6, barW, gaugeH);

        ctx.fillStyle = "#E23636";
        ctx.fillRect(barX, gaugeY, Math.max(0, splitX - barX), gaugeH);
        ctx.fillStyle = "#1E1E1E";
        ctx.fillRect(splitX, gaugeY, Math.max(0, barX + barW - splitX), gaugeH);

        // Diagonal yellow divider slash at exact split point
        ctx.save();
        ctx.beginPath();
        ctx.rect(barX, gaugeY, barW, gaugeH);
        ctx.clip();
        ctx.fillStyle = "#FFD400";
        ctx.beginPath();
        ctx.moveTo(splitX - 8, gaugeY + gaugeH);
        ctx.lineTo(splitX + 2, gaugeY);
        ctx.lineTo(splitX + 12, gaugeY);
        ctx.lineTo(splitX + 2, gaugeY + gaugeH);
        ctx.closePath();
        ctx.fill();
        ctx.restore();

        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 5;
        ctx.strokeRect(barX, gaugeY, barW, gaugeH);

        // Live vote summary text
        const gap = Math.abs(pctA - pctB);
        const statusWord = gap <= 10 ? "🔥 초접전 진행 중!" : (pctA > pctB ? (meta.a.short + " 리드 중!") : (meta.b.short + " 리드 중!"));
        ctx.fillStyle = "#52504A";
        ctx.font = "800 24px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("실시간 누적 " + total.toLocaleString() + "명 참여  ·  " + statusWord, W / 2, cy + 872);

        // 8. Bottom CTA Footer Strip
        const footH = 74;
        const footY = cy + ch - footH;
        ctx.fillStyle = "#111111";
        ctx.fillRect(cx, footY, cw, footH);
        ctx.fillStyle = "#FFD400";
        ctx.font = "900 26px Pretendard, 'Malgun Gothic', sans-serif";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText("당신의 선택은? 지금 투표하기 👉 carissue.koo1000.com", W / 2, footY + footH / 2 + 1);

        // Outer black card border
        ctx.strokeStyle = "#111111";
        ctx.lineWidth = 6;
        ctx.strokeRect(cx, cy, cw, ch);
    }

    function ensureShareModal() {
        let modal = document.getElementById("arenaShareModal");
        if (modal) return modal;

        modal = document.createElement("div");
        modal.id = "arenaShareModal";
        modal.className = "arena-share-modal";
        modal.innerHTML = `
            <div class="arena-share-dialog" role="dialog" aria-modal="true" aria-labelledby="arenaShareBadge">
                <div class="arena-share-head">
                    <span class="badge-yellow" id="arenaShareBadge">LIVE VOTE CERTIFICATE</span>
                    <button type="button" class="arena-share-x" id="arenaShareCloseX" aria-label="닫기">&times;</button>
                </div>

                <div class="arena-canvas-wrap">
                    <canvas id="arenaResultCanvas" class="arena-result-canvas" width="1080" height="1080"></canvas>
                </div>

                <div class="arena-bonus-box" id="arenaBonusBox">
                    <div class="arena-bonus-msg" id="arenaBonusMsg"></div>
                    <div class="arena-bonus-actions" id="arenaBonusActions" style="display:none;"></div>
                </div>

                <div class="arena-primary-actions">
                    <button type="button" class="arena-download-btn" id="arenaDownloadBtn">📥 결과 이미지 저장 (PNG)</button>
                    <button type="button" class="arena-copy-btn" id="arenaCopyLinkBtn">📋 공유 문구+링크 복사</button>
                </div>

                <div class="arena-social-label">SNS로 실시간 결과 바로 공유하기 (공유 시 +1 추가 투표권!)</div>
                <div class="arena-social-row">
                    <button type="button" class="arena-social-btn" data-social="x" aria-label="X 공유" title="X (트위터)">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
                        <span>X</span>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="threads" aria-label="Threads 공유" title="Threads">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M12.186 24h-.007c-3.581-.024-6.334-1.205-8.184-3.509C2.35 18.44 1.5 15.586 1.472 12.01v-.017c.03-3.579.879-6.43 2.525-8.482C5.845 1.205 8.6.024 12.18 0h.014c2.746.02 5.043.725 6.826 2.098 1.677 1.29 2.858 3.13 3.509 5.467l-2.04.569c-1.104-3.96-3.898-5.984-8.304-6.015-2.91.022-5.11.936-6.54 2.717C4.307 6.504 3.616 8.914 3.589 12c.027 3.086.718 5.496 2.057 7.164 1.43 1.783 3.631 2.698 6.54 2.717 2.623-.02 4.358-.631 5.8-2.045 1.647-1.613 1.618-3.593 1.09-4.798-.31-.71-.873-1.3-1.634-1.75-.192 1.352-.622 2.446-1.284 3.272-.886 1.102-2.14 1.704-3.73 1.79-1.202.065-2.361-.218-3.259-.801-1.063-.689-1.685-1.74-1.752-2.964-.065-1.19.408-2.285 1.33-3.082.88-.76 2.119-1.207 3.583-1.291a13.853 13.853 0 0 1 3.02.142c-.126-.742-.375-1.332-.75-1.757-.513-.586-1.308-.883-2.359-.89h-.029c-.844 0-1.992.232-2.721 1.32L7.734 7.847c.98-1.454 2.568-2.256 4.478-2.256h.044c3.194.02 5.097 1.975 5.287 5.388.108.046.216.094.321.142 1.49.7 2.58 1.761 3.154 3.07.797 1.82.871 4.79-1.548 7.158-1.85 1.81-4.094 2.628-7.277 2.65Zm1.003-11.69c-.242 0-.487.007-.739.021-1.836.103-2.98.946-2.916 2.143.067 1.256 1.452 1.839 2.784 1.767 1.224-.065 2.818-.543 3.086-3.71a10.5 10.5 0 0 0-2.215-.221Z"/></svg>
                        <span>Threads</span>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="instagram" aria-label="Instagram 공유" title="Instagram">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/></svg>
                        <span>인스타</span>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="kakao" aria-label="카카오톡 공유" title="카카오톡">
                        <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor"><path d="M12 3C6.477 3 2 6.463 2 10.736c0 2.735 1.816 5.137 4.55 6.512-.2.742-.726 2.69-.83 3.106-.13.52.19.512.4.373.164-.108 2.616-1.776 3.678-2.497.709.104 1.442.16 2.202.16 5.523 0 10-3.463 10-7.654C22 6.463 17.523 3 12 3z"/></svg>
                        <span>카톡</span>
                    </button>
                </div>

                <a href="/review.html" class="arena-compare-cta" id="arenaCompareBtn">제원비교하기 &rarr;</a>
            </div>
        `;
        document.body.appendChild(modal);

        modal.addEventListener("click", function (e) {
            if (e.target === modal) modal.style.display = "none";
        });
        modal.querySelector("#arenaShareCloseX").addEventListener("click", function () {
            modal.style.display = "none";
        });
        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape" && modal.style.display === "flex") {
                modal.style.display = "none";
            }
        });
        return modal;
    }

    function openShareModal(ctx) {
        const modal = ensureShareModal();
        const badgeEl = modal.querySelector("#arenaShareBadge");
        const canvasEl = modal.querySelector("#arenaResultCanvas");
        const bonusBoxEl = modal.querySelector("#arenaBonusBox");
        const bonusMsgEl = modal.querySelector("#arenaBonusMsg");
        const bonusActionsEl = modal.querySelector("#arenaBonusActions");
        const downloadBtn = modal.querySelector("#arenaDownloadBtn");
        const copyBtn = modal.querySelector("#arenaCopyLinkBtn");
        const compareBtn = modal.querySelector("#arenaCompareBtn");

        const matchId = ctx.matchId;
        const initA = ctx.initA;
        const initB = ctx.initB;
        const meta = ctx.meta;

        function getShareUrl() {
            if (window.location.origin && window.location.origin !== "null") {
                return window.location.origin + meta.reviewUrl;
            }
            return "https://carissue.koo1000.com" + meta.reviewUrl;
        }

        function refreshModalUI() {
            const state = readMatchState(matchId, initA, initB);
            const p = calcPcts(state);
            const activeChoice = state.lastChoice || state.voted || "a";

            if (state.bonusUsed) {
                badgeEl.textContent = "BONUS VOTED · COMPLETE";
            } else if (state.bonusGranted) {
                badgeEl.textContent = "BONUS +1 VOTE UNLOCKED!";
            } else if (ctx.mode === "already") {
                badgeEl.textContent = "ALREADY VOTED · SHARE FOR +1";
            } else {
                badgeEl.textContent = "MY VOTE CERTIFICATE";
            }

            renderResultCardCanvas(canvasEl, {
                meta: meta,
                choice: activeChoice,
                pctA: p.pctA,
                pctB: p.pctB,
                total: p.total,
                bonusUsed: state.bonusUsed
            });

            bonusBoxEl.classList.remove("is-granted", "is-used");
            if (state.bonusGranted && !state.bonusUsed) {
                bonusBoxEl.classList.add("is-granted");
                bonusMsgEl.textContent = "🎉 공유 보너스! 1회 추가 투표권이 지급되었습니다";
                bonusActionsEl.style.display = "grid";
                bonusActionsEl.innerHTML =
                    '<button type="button" class="arena-bonus-vote-btn" data-bonus-choice="a">🔥 ' + meta.a.short + ' +1표</button>' +
                    '<button type="button" class="arena-bonus-vote-btn" data-bonus-choice="b">🔥 ' + meta.b.short + ' +1표</button>';
                bonusActionsEl.querySelectorAll("[data-bonus-choice]").forEach(function (bBtn) {
                    bBtn.onclick = function () {
                        const chosen = bBtn.getAttribute("data-bonus-choice");
                        const latest = readMatchState(matchId, initA, initB);
                        if (!latest.bonusGranted || latest.bonusUsed) return;
                        latest[chosen] = (latest[chosen] || 0) + 1;
                        latest.bonusUsed = true;
                        latest.lastChoice = chosen;
                        saveMatchState(matchId, latest);
                        refreshModalUI();
                        showToast("🔥 추가 투표권(+1표)이 " + (chosen === "a" ? meta.a.short : meta.b.short) + "에 반영되었습니다!");
                    };
                });
            } else if (state.bonusUsed) {
                bonusBoxEl.classList.add("is-used");
                bonusMsgEl.textContent = "✅ 추가 투표권(+1표) 사용 완료! 최신 결과가 인증 카드에 반영되었습니다.";
                bonusActionsEl.style.display = "none";
                bonusActionsEl.innerHTML = "";
            } else if (ctx.mode === "already") {
                bonusMsgEl.textContent = "이미 기본 투표를 완료했습니다. 아래 공유 버튼을 누르면 +1회 추가 투표권이 즉시 지급됩니다!";
                bonusActionsEl.style.display = "none";
                bonusActionsEl.innerHTML = "";
            } else {
                bonusMsgEl.textContent = "💡 결과 이미지 저장 또는 SNS 공유 시 +1회 추가 투표권 즉시 지급! (매칭당 최대 1회)";
                bonusActionsEl.style.display = "none";
                bonusActionsEl.innerHTML = "";
            }

            compareBtn.href = meta.reviewUrl;
            compareBtn.textContent = "📊 " + meta.a.short + " vs " + meta.b.short + " 제원비교하기 →";
        }

        function grantBonusOnShare() {
            const state = readMatchState(matchId, initA, initB);
            if (state.voted && !state.bonusGranted && !state.bonusUsed) {
                state.bonusGranted = true;
                saveMatchState(matchId, state);
                refreshModalUI();
                showToast("🎉 공유 보너스! 1회 추가 투표권이 지급되었습니다");
                return true;
            }
            return false;
        }

        downloadBtn.onclick = function () {
            try {
                const dataUrl = canvasEl.toDataURL("image/png");
                const link = document.createElement("a");
                link.download = "carissue-vote-" + (meta.slug || matchId) + ".png";
                link.href = dataUrl;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                const granted = grantBonusOnShare();
                if (!granted) {
                    showToast("📥 1080×1080px 결과 인증 카드 PNG 저장 완료!");
                }
            } catch (err) {
                showToast("이미지 저장에 실패했습니다. 스크린샷으로 공유해 주세요.");
            }
        };

        copyBtn.onclick = function () {
            const state = readMatchState(matchId, initA, initB);
            const p = calcPcts(state);
            const viralText = buildViralShareText(meta, p.pctA, p.pctB, getShareUrl());
            copyTextToClipboard(viralText, function () {
                const granted = grantBonusOnShare();
                copyBtn.textContent = "✓ 문구+링크 복사 완료!";
                setTimeout(function () {
                    copyBtn.textContent = "📋 공유 문구+링크 복사";
                }, 2000);
                if (!granted) {
                    showToast("📋 바이럴 공유 문구와 링크가 복사되었습니다!");
                }
            });
        };

        modal.querySelectorAll(".arena-social-btn").forEach(function (btn) {
            btn.onclick = function () {
                const target = btn.getAttribute("data-social");
                const state = readMatchState(matchId, initA, initB);
                const p = calcPcts(state);
                const shareUrl = getShareUrl();
                const viralText = buildViralShareText(meta, p.pctA, p.pctB, shareUrl);

                if (target === "x") {
                    const xText = viralText.replace(" 👉 " + shareUrl, "");
                    window.open(
                        "https://twitter.com/intent/tweet?text=" + encodeURIComponent(xText) + "&url=" + encodeURIComponent(shareUrl),
                        "_blank",
                        "noopener,noreferrer"
                    );
                    grantBonusOnShare();
                } else if (target === "threads") {
                    window.open(
                        "https://www.threads.net/intent/post?text=" + encodeURIComponent(viralText),
                        "_blank",
                        "noopener,noreferrer"
                    );
                    grantBonusOnShare();
                } else {
                    copyTextToClipboard(viralText, function () {
                        const granted = grantBonusOnShare();
                        if (!granted) {
                            showToast(target === "instagram"
                                ? "📋 인스타 공유 문구 복사 완료! 위 PNG 이미지와 함께 업로드하세요."
                                : "📋 카카오톡 공유 문구+링크가 복사되었습니다!");
                        }
                    });
                }
            };
        });

        refreshModalUI();
        modal.style.display = "flex";
    }

    document.addEventListener("DOMContentLoaded", function () {
        const containerUpdaters = [];

        document.querySelectorAll("[data-match-id]").forEach(function (container) {
            const matchId = container.getAttribute("data-match-id");
            const initA = parseInt(container.getAttribute("data-init-a") || "50", 10);
            const initB = parseInt(container.getAttribute("data-init-b") || "50", 10);
            const isMainCard = container.classList.contains("bigmatch-card");

            const btns = container.querySelectorAll("[data-choice]");
            const pickBtns = container.querySelectorAll("button[data-choice]");
            const barA = container.querySelector('[data-role="bar-a"]');
            const barB = container.querySelector('[data-role="bar-b"]');
            const labelA = container.querySelector('[data-role="label-a"]');
            const labelB = container.querySelector('[data-role="label-b"]');
            const totalEl = container.querySelector('[data-role="total"]');

            const fallbackA = pickBtns[0] ? (pickBtns[0].querySelector(".vs-pick-name")?.textContent || pickBtns[0].textContent.trim()) : "A";
            const fallbackB = pickBtns[1] ? (pickBtns[1].querySelector(".vs-pick-name")?.textContent || pickBtns[1].textContent.trim()) : "B";
            const meta = MATCH_META[matchId] || {
                slug: "",
                category: "역대급 라이벌 투표전",
                a: { name: fallbackA, short: fallbackA, persona: "당신의 선택이 반영되었습니다!" },
                b: { name: fallbackB, short: fallbackB, persona: "당신의 선택이 반영되었습니다!" },
                reviewUrl: "/review.html"
            };

            function renderReaction(state, pctA, pctB) {
                if (!isMainCard || !state.voted) return;
                let box = container.querySelector(".comic-reaction-box");
                if (!box) {
                    box = document.createElement("div");
                    box.className = "comic-reaction-box";
                    const gaugeTrack = container.querySelector(".vs-gauge-track");
                    if (gaugeTrack && gaugeTrack.parentNode) {
                        gaugeTrack.insertAdjacentElement("afterend", box);
                    } else {
                        container.appendChild(box);
                    }
                }
                const activeChoice = state.lastChoice || state.voted;
                const picked = activeChoice === "a" ? meta.a : meta.b;
                const pickedPct = activeChoice === "a" ? pctA : pctB;
                const bonusNote = (state.bonusGranted && !state.bonusUsed)
                    ? '<div class="comic-bonus-pill">🎉 공유 보너스 +1회 추가 투표권 사용 가능! 위 차량을 한 번 더 클릭하세요</div>'
                    : (state.bonusUsed ? '<div class="comic-bonus-pill">✅ 보너스 +1표 추가 투표 반영 완료</div>' : "");

                box.innerHTML = `
                    <div class="comic-reaction-text">
                        <strong>${picked.persona}</strong> 현재 <span>${picked.name}</span> 지지자 <strong>${pickedPct}%</strong>와 함께하고 있습니다.
                        ${bonusNote}
                    </div>
                    <div class="comic-reaction-actions">
                        <a href="${meta.reviewUrl}" class="reaction-cta-btn">[제원비교하기 &middot; 스펙·가격 상세 비교 &rarr;]</a>
                        <button type="button" class="reaction-share-btn">[결과 카드 공유 · +1표]</button>
                    </div>
                `;
                box.querySelector(".reaction-share-btn").addEventListener("click", function () {
                    openShareModal({
                        mode: "first",
                        matchId: matchId,
                        initA: initA,
                        initB: initB,
                        meta: meta
                    });
                });
            }

            function render() {
                const state = readMatchState(matchId, initA, initB);
                const p = calcPcts(state);
                if (barA) barA.style.width = p.pctA + "%";
                if (barB) barB.style.width = p.pctB + "%";
                if (labelA) labelA.textContent = meta.a.short + " " + p.pctA + "%";
                if (labelB) labelB.textContent = meta.b.short + " " + p.pctB + "%";
                if (totalEl) totalEl.textContent = "총 " + p.total.toLocaleString() + "명 참여";

                const activeChoice = state.lastChoice || state.voted;
                btns.forEach(function (btn) {
                    btn.classList.toggle("voted", btn.getAttribute("data-choice") === activeChoice);
                });

                renderReaction(state, p.pctA, p.pctB);
            }

            containerUpdaters.push({ matchId: matchId, render: render });

            btns.forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const choice = btn.getAttribute("data-choice");
                    const state = readMatchState(matchId, initA, initB);

                    if (!state.voted) {
                        // 1) 매칭당 기본 1회 투표
                        state[choice] = (state[choice] || 0) + 1;
                        state.voted = choice;
                        state.lastChoice = choice;
                        state.votedAt = Date.now();
                        saveMatchState(matchId, state);

                        openShareModal({
                            mode: "first",
                            matchId: matchId,
                            initA: initA,
                            initB: initB,
                            meta: meta
                        });
                    } else if (state.bonusGranted && !state.bonusUsed) {
                        // 2) 공유 보너스 추가 투표권(+1회) 사용
                        state[choice] = (state[choice] || 0) + 1;
                        state.bonusUsed = true;
                        state.lastChoice = choice;
                        saveMatchState(matchId, state);
                        showToast("🔥 공유 보너스 +1표가 " + (choice === "a" ? meta.a.short : meta.b.short) + "에 반영되었습니다!");

                        openShareModal({
                            mode: "bonus_done",
                            matchId: matchId,
                            initA: initA,
                            initB: initB,
                            meta: meta
                        });
                    } else {
                        // 3) 이미 기본 투표 완료 (공유 전이면 공유 보너스 안내, 사용 완료면 결과 카드만 노출)
                        openShareModal({
                            mode: "already",
                            matchId: matchId,
                            initA: initA,
                            initB: initB,
                            meta: meta
                        });
                    }
                });
            });

            render();
        });

        window.addEventListener("carissue:voteUpdated", function (e) {
            const targetId = e.detail && e.detail.matchId;
            containerUpdaters.forEach(function (item) {
                if (!targetId || item.matchId === targetId) {
                    item.render();
                }
            });
        });

        // Automotive Magazine Highlighter Scroll Trigger (30% from bottom)
        const targets = document.querySelectorAll(".article-body mark, .post-content mark, article p mark, .post-content strong, article p strong, .highlight, .comic-highlight");
        if (targets.length) {
            if (!("IntersectionObserver" in window)) {
                targets.forEach(function (el) { el.classList.add("is-highlighted"); });
            } else {
                const observer = new IntersectionObserver(
                    function (entries) {
                        entries.forEach(function (entry) {
                            if (entry.isIntersecting) {
                                entry.target.classList.add("is-highlighted");
                                observer.unobserve(entry.target);
                            }
                        });
                    },
                    { rootMargin: "0px 0px -30% 0px", threshold: 0.05 }
                );
                targets.forEach(function (el) { observer.observe(el); });
            }
        }
    });
})();
