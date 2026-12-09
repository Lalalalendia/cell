# CELL

Узкоспециализированная образовательная игра о клетках крови.

## Цель
Игрок распознаёт клетки по морфологии и изучает их реальные функции через короткие игровые сценарии. Никакой экономики или управления лабораторией.

## Текущая версия — автономный прототип 0.9

Пять классов лейкоцитов, 150 реальных образцов (по 30 на класс), семь учебных сценариев и три режима распознавания. Фотографии и выделенные PNG находятся в генерируемой сборке, а не в Git. Морфологическая экспертиза реальных образцов пока не выполнена.

### Как запустить

1. Откройте успешный запуск [CELL Integration](https://github.com/Lalalalendia/cell/actions/workflows/model-catalog.yml) на main и скачайте артефакт **cell-game-offline** (доступен вошедшим в GitHub пользователям до истечения срока хранения).
2. Распакуйте архив целиком, не переносите один HTML отдельно. Откройте `index.html` в современном браузере.
3. Игра: WASD / стрелки или нажатие на поле — движение; пробел или кнопка — действие текущей роли. Камера поддерживает обзор и крупный план. Выбор класса и образца расположен под полем.
4. Тренажёр: `atlas.html` — фото → класс, PNG → класс, класс → фото; локальная история и повторение ошибок.
5. Справочник: `reference.html` — фото и PNG, морфология, функции, переход к учебному сценарию выбранного экземпляра. Подтипы лимфоцитов выбираются как роли, а не определяются по снимку.

Исходный checkout без каталога предоставляет схему нейтрофила и текстовый справочник, но не полный набор реальных образцов. Сервер, аккаунт, сеть во время игры не требуются. История обучения зависит от поддержки localStorage для file://.

### Экспертная проверка

Из того же запуска скачайте **cell-model03-catalog**, распакуйте и откройте `review/index.html`. Сравните фото, цветное представление исходной маски и PNG, сохраните явное заключение и экспортируйте полный CSV. Проверенные человеком заключения импортируются отдельной командой MODEL-04, а не подменяют экспериментальную сборку. Не выставлять заключения автоматически. Не для клинической диагностики.

### Контроль и дальнейший план

- [Визуальная матрица](docs/visual-audit.md): UI-03 — UI-07, 28/28 стартовых комбинаций игрового поля и действия при 320/390 × 760 в Chromium; это не гарантия всех устройств.
- [Архитектурные ограничения](docs/architecture.md): обязательные лимиты, реестр модулей, неизменность моделей и проверка CI.
- Модульные проверки: `node --test tests/*.test.cjs`; `python -m pip install Pillow==11.3.0 PyYAML==6.0.2`; `python -m unittest discover -s tests -p 'test_*.py' -v`.
- Следующие приоритеты: реальный пользовательский проход игры/тренажёра, экспертная проверка 150 образцов и проверенная сборка; расширение функций/набора только после этих проверок.
- Не добавлять изображения без проверенных прав. Размеры класса — ориентиры из биологических источников, а не измерения конкретного кропа; игровые скорости, расстояния и длительности условны.

## История технических этапов

Ниже — исторические описания пакетов и их состояние в момент реализации, а не актуальные ограничения всех последующих версий.

## MODEL-01: реальные растровые модели

Используем существующие маски WBCAtt+, а не переобучаем сегментатор.
- Источник фото: [Barcelona PBC](https://doi.org/10.17632/snkd93bnjr.1), CC BY 4.0.
- Источник масок: [WBCAtt+](https://doi.org/10.57967/hf/8143), датасет отмечен MIT; исходные фото остаются CC BY 4.0.
- [Описание формата](https://github.com/apple2373/wbcattplus/blob/main/data/PBC/pbcseg_final_v1_viz.ipynb).
- Классы 1/2/5 — цитоплазма/ядро/вакуоли. Остальное удаляется. RGB внутри маски не меняется. Сохраняются исходник, маска, PNG с alpha, атрибуция и SHA-256 в manifest.json.
- Экспериментальный workflow MODEL-01 скачивает архив и собирает три модели в артефакт. Скачанные данные не коммитятся.
- Извлеките PNG из артефакта и откройте его через поле выбора файла в index.html. Движение использует обратимую по площади аффинную деформацию вдоль направления движения; это не биофизическая модель.
- Проверки: `node --test tests/*.test.cjs`; `python -m pip install Pillow==11.3.0`; `python -m unittest discover -s tests -p 'test_*.py' -v`.
- Независимая визуальная и морфологическая проверка остаётся обязательной перед масштабированием. Фотографии пока не поставляются в самом приложении.

Локальный запуск обработки: `python tools/build_models.py pbcseg_final_v1.tar attributes.csv output --limit 3`.

## SIM-02: browser acceptance

The existing real-sample workflow now launches pinned Playwright Chromium on Ubuntu 24.04. Three generated PNGs are opened through the actual file input; their checksums and canvas draw dimensions are verified. Keyboard, pointer/touch, deformation matrix, invalid import, switching back to the schematic model, range rejection, phagocytosis, completion, restart, and 320/390 px layouts are tested. The observer records real drawImage calls without intercepting game behavior. No production test hooks and no direct state mutations.
- Browser evidence: `sim-02-browser-evidence` artifact (page/canvas screenshots, magnified details, JSON proof).
- Local: `python -m pip install Pillow==11.3.0 playwright==1.51.0`, `python -m playwright install chromium`, `python tests/browser_smoke.py output browser-evidence`.
- Game timing and cell sizes are still educational game parameters, not measured physiology.
- Technical browser acceptance is separate from specialist morphology validation and release.

## MODEL-02: balanced real-cell catalog

`python -m tools.build_catalog pbcseg_final_v1.tar attributes.csv catalog --per-class 20`.
Five classes, 20 distinct source photographs each; deterministic selection within class, raw source hashes pinned in CI. The catalog retains original label/metadata, source photo, mask, transparent sprite, SHA-256 and exact pixel audit. All selected cells must have nucleus/cytoplasm, foreground away from crop boundary, at least 256 foreground pixels and at least 95% of foreground in the largest 8-connected component. Nucleus fraction limits 0.01–0.99 are broad technical sanity bounds, not clinical thresholds. Rejected candidates and reasons are recorded, not silently counted as accepted. Source and class shortage fail closed. No assets committed to Git. Five visual contact sheets show photo/mask/sprite for every accepted sample. Expert review remains pending; sizes in pixels do not imply micrometers. The catalog is not wired into the game yet.

SIM-02 post-merge browser assertion intermittently failed at a 1e-8 determinant tolerance. Keep strict mathematical unit test and use bounded 2e-6 browser tolerance plus scale/off-axis checks and measured transform logging. No gameplay change.

## GAME-02: offline game with 100 real appearances

Download the **cell-game-offline** artifact, extract the directory, and open index.html. No network or server is required. The source checkout retains the schematic neutrophil and manual PNG import; generated image data is not committed to Git. The packaged build automatically loads the first real neutrophil and offers 20 appearances for each of five classes. Switching appearances preserves simulation progress; switching class resets the scenario. Non-neutrophils are movement-only previews, not fabricated combat units. Only the neutrophil has the existing chemotaxis/phagocytosis behavior.

Class facts use [ICSH morphology recommendations](https://doi.org/10.1111/ijlh.12327) and [Histology, White Blood Cell](https://www.ncbi.nlm.nih.gov/books/NBK563148/). Display radii reflect representative class diameters on a common illustrative scale, never individual crop pixel dimensions. Game speeds are not physiologic measurements. Nuclear fraction is nucleus / whole cell area, not nucleus / cytoplasm. Expert review remains pending.

`python -m tools.pack_game catalog offline-game` checks all three source hashes and bundles PNGs as local data URLs; no source photo/mask redistribution in the game bundle, and attribution plus original manifest retained. Chromium loads all 100 actual PNGs and checks behavior separation. Existing SIM-02 regression remains separate. No release or deployment.

## GAME-03: eosinophil surface-degranulation scenario

The second distinct gameplay profile uses a schematic helminth with an activating surface (no parasite species identification, antibody/receptor dynamics or claim of killing a real worm). Approach its capsule-shaped path, release granule proteins at contact via Space/button; four finite 25-point releases, 1.2 s cooldown, visible local burst. All these are game values. In real biology eosinophil granule proteins can damage certain helminths under experimental conditions, but in-vivo mechanisms and outcomes vary by species and context. References: https://pmc.ncbi.nlm.nih.gov/articles/PMC6168350/ and https://academic.oup.com/jleukbio/article/116/6/1301/7732373.

No bacteria or phagocytosis in the eosinophil scenario. Other three classes remain visual previews. Appearance switches preserve damage and remaining portions, reset restores the scenario, class switches remove previous targets. Existing neutrophil scenario remains unchanged. Eight new JS tests and five browser proof groups are added to the 100-real-specimen sweep. No deployment, expert morphology review remains pending.

## GAME-04: basophil histamine and vascular permeability

A sensitized basophil approaches an abstract multivalent allergen; Space or the dedicated action triggers a single illustrative release of histamine. Eight symbolic additional leakage tracers move through the vessel boundary during a three-second observation. No enemies, hit points or reward for provoking allergy. The baseline intentionally depicts only additional leakage, not absence of physiological permeability. IgE cross-linking on FcεRI is assumed, not simulated; other mediators and pathways are omitted. Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC10219851/ and https://academic.oup.com/immunotherapyadv/article/1/1/ltab008/6278309. Time, distance and tracer count are game parameters. Basophil movement is bounded to the illustrative vessel lumen, not a claim that basophils cannot leave vessels.

Preserve prior two scenarios, keep monocyte/lymphocyte previews, retain all 100 specimens and provenance. Eight new JS tests and five browser proof groups. No clinical validation or deployment.

## GAME-05: monocyte migration and differentiation

A real monocyte specimen approaches an activated endothelial region. A local action triggers a staged diapedesis animation; ordinary movement cannot cross the vessel wall. In tissue, a separate local signal permits time-compressed differentiation into a schematic macrophage, then proximity/cooldown-gated removal of three symbolic cellular remnants. The original monocyte image is never presented as a macrophage. Appearance changes preserve the stage and progress; restart returns to the real precursor. The four previous class behaviors and catalog remain isolated. Monocytes themselves can phagocytose, not all monocytes become macrophages, and many resident macrophages have embryonic origins. Gameplay does not simulate the full biology. Sources: https://doi.org/10.1038/nri3070 and https://doi.org/10.1038/nri3671. All timings, radii and distances are illustrative. Nine new JS checks and six browser proof groups; no deployment or expert morphology validation.

## GAME-06: three lymphocyte functional roles

All five catalog classes now have a scenario. The 20 WBCAtt+ lymphocyte images are labeled at class level only. B, CD8 T and NK are selectable educational roles, not image diagnoses. B: local cognate antigen A and assumed helper-T input; compressed differentiation to a distinct schematic plasma cell; selective antibody binding of two A antigens while B remains unbound. No destruction of antigens or simulation of clonal expansion. CD8: already-activated effector with a matching TCR; sufficient MHC I with peptide A is the sole qualifying target in this model. NK: the same field, but an illustrative conjunction of reduced inhibitory MHC I and activating stress signal; low MHC I alone is not sufficient here. Real receptor interactions are more complex. Successful cytotoxic recognition displays schematic apoptosis, no phagocytosis. Contact, times, sizes and target counts are game values. Role changes reset scenario without changing generic appearance; specimen changes preserve progress. Nine added JS tests and six browser proof groups, prior scenarios and catalog retained. References: https://www.ncbi.nlm.nih.gov/books/NBK27142/ ; https://www.ncbi.nlm.nih.gov/books/NBK26926/ ; https://pmc.ncbi.nlm.nih.gov/articles/PMC6700470/ . No expert morphology validation or release.

## UI-01: responsive interface and camera

Camera modes: Auto (desktop overview, close-up on viewports <=600 CSS px), Whole field, Close-up. Narrow close-up uses a 540×600 backing canvas and a 1.8× world transform, showing a 300×333.33 world-unit viewport centered on the player and clamped at edges. Compared with 960×540 overview at the same CSS width, the same cell's on-screen diameter increases 3.2×. Pointer coordinates invert the displayed transform; resize/rotation and view changes preserve the scenario. Overview is available to find off-screen targets. Camera changes do not change simulation geometry, collisions or speed. The background uses a separate deterministic pseudo-random seed (decorative cells only). Compact selectors and controls stay near the field; detailed facts and attribution are below the field. Role/subtype and schematic-model warnings remain visible. Six camera unit tests, four additional Chromium UI checks and two packaged catalog checks. Full prior scenario regression retained. No clinical validation or deployment.

## ARCH-01: repository rules

See [architecture policy](docs/architecture.md). Source metrics use pinned formatters and AST, explicit module registry and frozen legacy blob exceptions. The existing CELL CI enforces them. Architecture-only package; existing scenarios and model generation unchanged.

## ARCH-02: feature-first runtime

The HTML is markup only, styles are separate, and local classic scripts declare their direct dependencies. The runtime loader supports file:// without build tooling; the static registry checks loader dependencies, and the offline packer copies the dependency closure. Five scenario modules, shared simulation engine, scene/player renderers, input, catalog, HUD and app composition are separated. Browser observation names are retained as read-only compatibility getters. Deterministic parity tests compare every state frame against the accepted baseline c2df24b for all seven roles. No rule changes or dataset migration.

## ARCH-02b: remove the remaining legacy exceptions

Cell catalog validation is decomposed into independent predicates; dataset processing separates candidate selection, decoding, audit, persistence and report construction. Browser regression runners retain their original assertions and evidence but delegate to bounded scenario/phase functions. No policy exemptions remain. Exact manifest and gameplay regressions are required before merge. Dataset/build budgets and CI duplication are handled by DATA-03 and CI-01.

## DATA-03: metadata-only catalog and lossless external sprites

The offline bundle uses schema 2 and local SHA-256-addressed PNG files; no inline base64. Only the selected image is decoded at startup. The complete starter directory, both manifests, individual textures and class asset groups have enforced size budgets. Package creation is staged and verified before publication. Source manifests and pixels stay identical; source photos and masks remain in the full model artifact. External optional pack discovery is not implemented yet.

## CI-01: unified integration and exact model cache

Two workflows run on PR and main pushes. The integration workflow shares one verified source snapshot and one Chromium installation across both prior browser suites. Prepared model output is reused only with an exact source/builder/Pillow key and checked file inventory and manifests. Cold and warm proof markers distinguish real downloads/rebuilds from reuse. Existing evidence and offline artifacts are retained. Individual job timeouts are 5/10 minutes; p90 is a measured goal, not implied by the timeout. Local Python unit suite also needs PyYAML 6.0.2.

## ATLAS-01: morphology recognition

Open atlas.html or the link in the game. Three modes: source photograph to class, raster sprite to class, class to source photograph. Each session has ten randomized targets, two per class, without repeat targets; reverse choices contain one specimen of each class. Exactly one answer is recorded per question; feedback uses dataset labels, and per-class attempted/correct/wrong counters reset on new session or mode change. No server, persistent storage, diagnosis, or subtype inference. Original source photographs are copied byte-for-byte, with SHA-addressed paths, validated size/dimensions, and inclusion in existing model-group and starter budgets; masks remain in MODEL-02. Browser acceptance uses the same integration workflow and Chromium installation. Expert review remains pending.

## UI-02: offscreen navigation

Close-up shows one gold direction marker when a relevant goal is outside the visible field. The marker is screen-space, hides when the goal becomes visible or the scenario completes, and does not change movement, collision or action rules. Monocyte and B-cell stages choose the current task; observation/transformation stages need no arrow. CD8 and NK guidance uses positions of candidate cells only, never peptide/MHC/stress matching. Overview stays unchanged. Unit tests cover edge projection, partial visibility, all seven roles and non-disclosure of recognition signals; the real catalog browser verifies all seven guides and approach/overview behavior.

## ATLAS-02: local learning history

Per-catalog (source manifest SHA-256), per-mode history stores bounded counters and a pending flag per original photograph hash. Answers are committed once, immediately; a successful answer clears pending, but cumulative mistakes remain. Review includes up to ten unique pending specimens. Weak training picks the class with the highest historical error fraction among classes with mistakes, prioritizes pending examples, includes four weak-class targets and mixes all other classes (smaller catalogs may contain fewer); with no errors, it falls back to balanced practice. This is a simple practice heuristic, not a medical competency assessment. Storage is browser/path dependent on file://; blocked/corrupt storage has explicit status and safe in-memory fallback. No sync, account, or cross-tab coordination. Confirmed clear removes current catalog history across all modes, and restarts the session. Existing balanced mode and gameplay preserved.

## ATLAS-03: educational morphology feedback

After each answer, show the class's typical nuclear and cytoplasmic features, recognition clue, and variation caveat. A wrong answer also shows the selected class side by side. The panel and its previous contents are cleared before each new question; no class hints are added to unanswered tasks. Content paraphrases the ICSH recommendations (https://doi.org/10.1111/ijlh.12327) and Duke normal blood smear teaching material (https://pathology.oit.duke.edu/hematopoietic/hematopoietic.html). These are class-level descriptions, not annotations or expert verification of the individual dataset specimens. No new assets, external runtime requests, diagnosis, or subtype inference. Tests cover all class pairs and explanation timing across all three modes.

## ATLAS-04: illustrated class reference

Open reference.html from the game or identification trainer. Browse all five classes and the original photo / segmented PNG pair for each of the 100 existing specimens. Both images decode and match dimensions before the pair is shown; stale async selections cannot overwrite the current pair. Only the selected pair is loaded, without new image assets. Class-level size, morphology and biological function reuse the accepted descriptions; seven game roles are described separately with explicit simulation caveats. Source checkout without a catalog still provides class facts. Images are fitted, not calibrated for physical scale; mask-derived nuclear fraction is not a clinical measurement. Navigation is ordinary offline page navigation (unsaved in-progress session/game state is not transferred; saved learning history stays on the trainer page). Browser acceptance visits every pair, verifies navigation and missing-catalog behavior, and captures 320px layout evidence. No new workflow or browser installation.

## MODEL-03: expanded catalog and human review queue

The integrated starter now targets 30 real specimens per class (150 total). Deterministic MODEL-02 selection and every original technical threshold are unchanged. CI checks the canonical full-record SHA-256 for the first 20 specimens of each class against the independently downloaded accepted 100-specimen manifest; changing an old record blocks acceptance. The expanded source snapshot is downloaded at most once and sealed under the new exact cache key. The catalog artifact contains original photos, indexed masks, lossless PNGs, class contact sheets and review/REVIEW.csv plus REVIEW_SUMMARY.json. All review entries are pending; relative technical priority flags and upstream annotation distributions guide a human reviewer, not automatic clinical or morphological approval. No verdict is imported into the game. Existing source labels are unchanged. All 150 pairs are tested in the game and reference, with existing data/CI budgets. Verified prefix compatibility permits a one-time copy of older history at the same browser origin/path; new history takes precedence, and no existing keys are deleted. File:// storage portability is not guaranteed. The original source catalog SHA changes; no new upstream dataset or network requests at runtime.

## MODEL-04: import human review and build a separate filtered bundle

Complete review/REVIEW.csv from the matching MODEL-03 artifact. Keep all rows and immutable catalog/class/path/hash columns. Pending rows must have empty conclusion fields. For actual reviews set expert_status=reviewed, reviewer, label_assessment (agree/disagree/uncertain), mask_assessment (adequate/needs_correction/uncertain), decision (accept/reject/uncertain). Accept requires agree and adequate; reject/uncertain requires notes. Run `python -m tools.pack_game CATALOG OUTPUT --review COMPLETED.csv` with a new output directory. The importer validates every row against the exact catalog and the packer verifies all source image hashes before filtering. The reviewed bundle includes only accepted specimens, balanced by the smallest accepted class; it fails closed if any class has zero accepted specimens. Extra accepted specimens not used for balance are reported, not reclassified. REVIEW_RECEIPT.json records source/CSV hashes, counts and selected IDs without reviewer names or notes. SOURCE_CATALOG.json is the full original provenance manifest, not the playable sample list. History has a distinct subset-based identity, with no transfer of experimental results. All screens describe imported declarations accurately; reviewer identity/competence are not authenticated by this mechanism. Without --review the original experimental bundle is unchanged. No real review decisions are supplied or invented in CI: synthetic fixture images and synthetic declarations test the separate packaging and browser behavior, and no fixture bundle is published. Not for clinical diagnosis.

## ATLAS-05: offline human review workbench

Extract the full cell-model03-catalog artifact and open review/index.html. Filter by class, pending/priority/accepted/rejected/uncertain; compare source photograph, index-preserving colored mask preview and sprite, open unchanged originals, inspect technical metrics. Explicitly save a human conclusion (no default verdict); all three images must decode first. Unsaved edits lock navigation and export until saved or discarded. Saved decisions persist locally where file:// storage permits; export a full UTF-8 BOM CSV and import it to resume, with explicit replacement confirmation and immutable row identity checks. Reviewer and notes are bounded and leading spreadsheet formula prefixes are disallowed. The MODEL-04 CLI independently validates imported conclusions and image hashes; credentials are not authenticated. The workbench is attached only to a copy of the full catalog, outside the ordinary game bundle and sealed model cache. All real specimens start pending. No third-party runtime requests, automatic clinical assessment, or invented expert decisions.

## LEARN-01: переход из справочника к игровому действию

После декодирования фото и PNG справочник показывает ссылку на сценарий того же экземпляра. Для лимфоцита доступны три отдельных учебных роли B, CD8⁺ T и NK. Передаётся локальный fragment с классом, идентификатором и (только для лимфоцита) ролью; загрузчик проверяет принадлежность экземпляра текущему каталогу. Невалидная ссылка открывает стандартный нейтрофил, сообщает об ошибке в сведениях о каталоге и не обращается к произвольному пути. При отсутствии каталога нет ссылок на недоступные сценарии. Новая страница запускает новый сценарий; прогресс прошлой игры не переносится. Браузерная приёмка проверяет все семь переходов с не первым образцом и семь некорректных ссылок. Новых моделей, сетевых запросов, экспертных заключений и релиза нет.
