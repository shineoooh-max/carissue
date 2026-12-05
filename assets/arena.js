/* CARISSUE VS ARENA - Unified Voting, Instant Share Modal, 24h Bonus Vote & Highlighter */
(function () {
    const DAY_MS = 24 * 60 * 60 * 1000;

    const MATCH_META = {
        bigmatch_5series_vs_eclass: {
            a: { name: "BMW 5시리즈(G60)", persona: "당신은 '날카로운 주행감'을 택한 오너 드라이버!" },
            b: { name: "벤츠 E클래스(W214)", persona: "당신은 '압도적 럭셔리 하차감'을 택한 품격파!" },
            reviewUrl: "/review/bmw-g60-vs-benz-w214.html"
        },
        rival_sorento_vs_santafe: {
            a: { name: "쏘렌토(MQ4)", persona: "당신은 '완성형 밸런스'를 중시하는 실속 패밀리파!" },
            b: { name: "싼타페(MX5)", persona: "당신은 '압도적 실내 공간과 차박'을 택한 아웃도어파!" },
            reviewUrl: "/review/sorento-mq4-vs-santafe-mx5.html"
        },
        rival_grandeur_vs_k8: {
            a: { name: "현대 그랜저(GN7)", persona: "당신은 '중후한 플래그십 존재감'을 택한 정통파!" },
            b: { name: "기아 K8", persona: "당신은 '세련된 패스트백 감성'을 택한 트렌드세터!" },
            reviewUrl: "/review/grandeur-gn7-vs-k8-gl3.html"
        },
        rival_gv70_vs_glc: {
            a: { name: "제네시스 GV70", persona: "당신은 '풀옵션 가성비와 최강 AS'를 택한 스마트 오너!" },
            b: { name: "벤츠 GLC", persona: "당신은 '삼각별 프리미엄 감성'을 택한 럭셔리 SUV파!" },
            reviewUrl: "/review.html"
        },
        rival_ioniq5_vs_modely: {
            a: { name: "현대 아이오닉5", persona: "당신은 '800V 초급속 충전과 승차감'을 택한 실용 전기차파!" },
            b: { name: "테슬라 모델Y", persona: "당신은 '압도적 소프트웨어와 슈퍼차저'를 택한 테크 리더!" },
            reviewUrl: "/review.html"
        }
    };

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
        }, 2600);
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
                    <span class="badge-yellow" id="arenaShareBadge">MY VOTE CERTIFICATE</span>
                    <button type="button" class="arena-share-x" id="arenaShareCloseX" aria-label="닫기">&times;</button>
                </div>
                <div class="arena-share-banner" id="arenaShareBanner"></div>
                <div class="arena-share-sub" id="arenaShareSub" style="display:none;"></div>
                <button type="button" class="arena-copy-btn" id="arenaCopyLinkBtn">페이지 링크 복사하기</button>
                <div class="arena-social-label">SNS로 내 선택 공유하기</div>
                <div class="arena-social-row">
                    <button type="button" class="arena-social-btn" data-social="threads" aria-label="Threads 공유" title="Threads">
                        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M12.186 24h-.007c-3.581-.024-6.334-1.205-8.184-3.509C2.35 18.44 1.5 15.586 1.472 12.01v-.017c.03-3.579.879-6.43 2.525-8.482C5.845 1.205 8.6.024 12.18 0h.014c2.746.02 5.043.725 6.826 2.098 1.677 1.29 2.858 3.13 3.509 5.467l-2.04.569c-1.104-3.96-3.898-5.984-8.304-6.015-2.91.022-5.11.936-6.54 2.717C4.307 6.504 3.616 8.914 3.589 12c.027 3.086.718 5.496 2.057 7.164 1.43 1.783 3.631 2.698 6.54 2.717 2.623-.02 4.358-.631 5.8-2.045 1.647-1.613 1.618-3.593 1.09-4.798-.31-.71-.873-1.3-1.634-1.75-.192 1.352-.622 2.446-1.284 3.272-.886 1.102-2.14 1.704-3.73 1.79-1.202.065-2.361-.218-3.259-.801-1.063-.689-1.685-1.74-1.752-2.964-.065-1.19.408-2.285 1.33-3.082.88-.76 2.119-1.207 3.583-1.291a13.853 13.853 0 0 1 3.02.142c-.126-.742-.375-1.332-.75-1.757-.513-.586-1.308-.883-2.359-.89h-.029c-.844 0-1.992.232-2.721 1.32L7.734 7.847c.98-1.454 2.568-2.256 4.478-2.256h.044c3.194.02 5.097 1.975 5.287 5.388.108.046.216.094.321.142 1.49.7 2.58 1.761 3.154 3.07.797 1.82.871 4.79-1.548 7.158-1.85 1.81-4.094 2.628-7.277 2.65Zm1.003-11.69c-.242 0-.487.007-.739.021-1.836.103-2.98.946-2.916 2.143.067 1.256 1.452 1.839 2.784 1.767 1.224-.065 2.818-.543 3.086-3.71a10.5 10.5 0 0 0-2.215-.221Z"/></svg>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="x" aria-label="X 공유" title="X">
                        <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="instagram" aria-label="Instagram 링크 복사" title="Instagram">
                        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/></svg>
                    </button>
                    <button type="button" class="arena-social-btn" data-social="kakao" aria-label="Kakao 링크 복사" title="KakaoTalk">
                        <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M12 3C6.477 3 2 6.463 2 10.736c0 2.735 1.816 5.137 4.55 6.512-.2.742-.726 2.69-.83 3.106-.13.52.19.512.4.373.164-.108 2.616-1.776 3.678-2.497.709.104 1.442.16 2.202.16 5.523 0 10-3.463 10-7.654C22 6.463 17.523 3 12 3z"/></svg>
                    </button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        modal.addEventListener("click", function (e) {
            if (e.target === modal) modal.style.display = "none";
        });
        modal.querySelector("#arenaShareCloseX").addEventListener("click", function () {
            modal.style.display = "none";
        });
        return modal;
    }

    function openShareModal(opts) {
        const modal = ensureShareModal();
        const badgeEl = modal.querySelector("#arenaShareBadge");
        const bannerEl = modal.querySelector("#arenaShareBanner");
        const subEl = modal.querySelector("#arenaShareSub");
        const copyBtn = modal.querySelector("#arenaCopyLinkBtn");
        const pageUrl = window.location.href;

        const trendText = opts.pct >= 50 ? `현재 ${opts.pct}% 우세 중` : `현재 ${opts.pct}% 추격 중`;
        const shareText = `나는 ${opts.carName}에 한 표! ${trendText} — CARISSUE VS ARENA`;

        if (opts.mode === "already") {
            badgeEl.textContent = "ALREADY VOTED · 24H";
            subEl.textContent = "이미 오늘의 기본 투표를 완료했습니다.";
            subEl.style.display = "block";
            copyBtn.textContent = opts.bonusUsed
                ? "보너스 +1표 반영 완료! ✓ (링크 복사하기)"
                : "⚡ 결과 공유하고 내 픽 지지율 올리기 (+1표)";
        } else {
            badgeEl.textContent = "MY VOTE CERTIFICATE";
            subEl.style.display = "none";
            copyBtn.textContent = "페이지 링크 복사하기";
        }

        bannerEl.textContent = `나는 ${opts.carName}에 한 표! ${trendText}`;

        function grantBonusIfEligible() {
            if (opts.mode === "already" && typeof opts.onBonus === "function") {
                const granted = opts.onBonus();
                if (granted) {
                    const updatedPct = opts.getPct();
                    const updatedTrend = updatedPct >= 50 ? `현재 ${updatedPct}% 우세 중` : `현재 ${updatedPct}% 추격 중`;
                    bannerEl.textContent = `나는 ${opts.carName}에 한 표! ${updatedTrend}`;
                    copyBtn.textContent = "보너스 +1표 반영 완료! ✓";
                    showToast("보너스 +1표가 반영되었습니다!");
                }
            }
        }

        function copyLink() {
            grantBonusIfEligible();
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(pageUrl).then(function () {
                    const prev = copyBtn.textContent;
                    copyBtn.textContent = "링크 복사 완료! ✓";
                    setTimeout(function () {
                        copyBtn.textContent = prev.includes("보너스") ? "보너스 +1표 반영 완료! ✓ (링크 복사하기)" : "페이지 링크 복사하기";
                    }, 2000);
                });
            } else {
                prompt("아래 링크를 복사하세요:", pageUrl);
            }
        }

        copyBtn.onclick = copyLink;

        modal.querySelectorAll(".arena-social-btn").forEach(function (btn) {
            btn.onclick = function () {
                const target = btn.getAttribute("data-social");
                grantBonusIfEligible();
                if (target === "x") {
                    window.open("https://twitter.com/intent/tweet?text=" + encodeURIComponent(shareText) + "&url=" + encodeURIComponent(pageUrl), "_blank");
                } else if (target === "threads") {
                    window.open("https://www.threads.net/intent/post?text=" + encodeURIComponent(shareText + " " + pageUrl), "_blank");
                } else {
                    copyLink();
                }
            };
        });

        modal.style.display = "flex";
    }

    document.addEventListener("DOMContentLoaded", function () {
        document.querySelectorAll("[data-match-id]").forEach(function (container) {
            const matchId = container.getAttribute("data-match-id");
            const initA = parseInt(container.getAttribute("data-init-a") || "50", 10);
            const initB = parseInt(container.getAttribute("data-init-b") || "50", 10);
            const storageKey = "carissue_arena_" + matchId;
            const isMainCard = container.classList.contains("bigmatch-card");

            let state = { a: initA, b: initB, voted: null, votedAt: 0, bonusUsed: false };
            try {
                const saved = JSON.parse(localStorage.getItem(storageKey));
                if (saved && typeof saved.a === "number" && typeof saved.b === "number") {
                    state = Object.assign(state, saved);
                }
            } catch (e) {}

            // 24시간 경과 시 일일 투표 잠금 해제
            if (state.voted && state.votedAt && Date.now() - state.votedAt >= DAY_MS) {
                state.voted = null;
                state.votedAt = 0;
                state.bonusUsed = false;
            }

            const btns = container.querySelectorAll("[data-choice]");
            const pickBtns = container.querySelectorAll("button[data-choice]");
            const barA = container.querySelector('[data-role="bar-a"]');
            const barB = container.querySelector('[data-role="bar-b"]');
            const labelA = container.querySelector('[data-role="label-a"]');
            const labelB = container.querySelector('[data-role="label-b"]');
            const totalEl = container.querySelector('[data-role="total"]');

            const meta = MATCH_META[matchId] || {
                a: { name: pickBtns[0] ? (pickBtns[0].querySelector(".vs-pick-name")?.textContent || pickBtns[0].textContent.trim()) : "A", persona: "당신의 선택이 반영되었습니다!" },
                b: { name: pickBtns[1] ? (pickBtns[1].querySelector(".vs-pick-name")?.textContent || pickBtns[1].textContent.trim()) : "B", persona: "당신의 선택이 반영되었습니다!" },
                reviewUrl: "/review.html"
            };

            function getCurrentPcts() {
                const total = state.a + state.b;
                const pctA = total > 0 ? Math.round((state.a / total) * 100) : 50;
                return { pctA, pctB: 100 - pctA, total };
            }

            function saveState() {
                try {
                    localStorage.setItem(storageKey, JSON.stringify(state));
                } catch (e) {}
            }

            function renderReaction(pctA, pctB) {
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
                const picked = state.voted === "a" ? meta.a : meta.b;
                const pickedPct = state.voted === "a" ? pctA : pctB;
                box.innerHTML = `
                    <div class="comic-reaction-text">
                        <strong>${picked.persona}</strong> 현재 <span>${picked.name}</span> 지지자 <strong>${pickedPct}%</strong>와 함께하고 있습니다.
                    </div>
                    <div class="comic-reaction-actions">
                        <a href="${meta.reviewUrl}" class="reaction-cta-btn">[왜 이 차가 앞설까? 스펙·실구매가 비교 &rarr;]</a>
                        <button type="button" class="reaction-share-btn">[내 선택 공유하기]</button>
                    </div>
                `;
                box.querySelector(".reaction-share-btn").addEventListener("click", function () {
                    const p = getCurrentPcts();
                    openShareModal({
                        mode: "first",
                        carName: picked.name,
                        pct: state.voted === "a" ? p.pctA : p.pctB
                    });
                });
            }

            function render() {
                const { pctA, pctB, total } = getCurrentPcts();
                if (barA) barA.style.width = pctA + "%";
                if (barB) barB.style.width = pctB + "%";
                if (labelA) labelA.textContent = meta.a.name.split("(")[0] + " " + pctA + "%";
                if (labelB) labelB.textContent = meta.b.name.split("(")[0] + " " + pctB + "%";
                if (totalEl) totalEl.textContent = "총 " + total.toLocaleString() + "명 참여";

                btns.forEach(function (btn) {
                    btn.classList.toggle("voted", btn.getAttribute("data-choice") === state.voted);
                });

                renderReaction(pctA, pctB);
            }

            btns.forEach(function (btn) {
                btn.addEventListener("click", function () {
                    const choice = btn.getAttribute("data-choice");
                    const isAlreadyVoted = Boolean(state.voted);

                    if (!isAlreadyVoted) {
                        // 첫 투표: 즉시 카운트 반영 + 공유 모달 자동 오픈
                        state[choice] = (state[choice] || 0) + 1;
                        state.voted = choice;
                        state.votedAt = Date.now();
                        state.bonusUsed = false;
                        saveState();
                        render();

                        const p = getCurrentPcts();
                        const picked = choice === "a" ? meta.a : meta.b;
                        openShareModal({
                            mode: "first",
                            carName: picked.name,
                            pct: choice === "a" ? p.pctA : p.pctB
                        });
                    } else {
                        // 24시간 내 재클릭: 추가 투표권(바이럴 공유) 모달 오픈
                        const p = getCurrentPcts();
                        const picked = state.voted === "a" ? meta.a : meta.b;
                        openShareModal({
                            mode: "already",
                            carName: picked.name,
                            pct: state.voted === "a" ? p.pctA : p.pctB,
                            bonusUsed: state.bonusUsed,
                            getPct: function () {
                                const np = getCurrentPcts();
                                return state.voted === "a" ? np.pctA : np.pctB;
                            },
                            onBonus: function () {
                                if (state.bonusUsed) return false;
                                state[state.voted] = (state[state.voted] || 0) + 1;
                                state.bonusUsed = true;
                                saveState();
                                render();
                                return true;
                            }
                        });
                    }
                });
            });

            render();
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
