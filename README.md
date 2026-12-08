# CELL

Узкоспециализированная образовательная игра о клетках крови.

## Цель
Игрок распознаёт клетки по морфологии и изучает их реальные функции через короткие игровые сценарии. Никакой экономики или управления лабораторией.

## Прототип 0.1
Откройте index.html в современном браузере (без сервера и зависимостей).
- WASD / стрелки или нажатие на поле — перемещение.
- Пробел / кнопка — фагоцитоз; удержание повторяет действие.
- Хемотаксис — условное автоматическое движение к ближайшей бактерии.
- Цель — поглотить 12 бактерий.

Процедурный рисунок нейтрофила является временной моделью. Скорость, размеры, время восстановления и дальность — игровые параметры, не биологические измерения. Переваривание показано условно. Фотографии и датасеты пока не загружены.

## Проверки
Node.js 22: `node --test tests/simulation.test.cjs`. Тесты исполняют реальное ядро симуляции из index.html, без DOM. Браузерная и экспертная проверка — отдельные этапы.

## План
1. SIM-01: минимальный нейтрофил, движение, бактерии, фагоцитоз — реализовано.
2. SIM-02: проверка браузерного управления, механик и визуального качества.
3. DATA-01: проверить лицензии PBC и WBCAtt+, выбрать фото и его маски, записать происхождение и идентификаторы.
4. MODEL-01: вырезать нейтрофил с помощью маски, сохранить растровую текстуру и сравнить деформацию каркаса с текущей процедурной отрисовкой. Не требовать SVG.
5. MODEL-02: проверить сохранение формы ядра, зернистости и границ клетки; не масштабировать до успешной проверки.
6. GAME-01: отделить данные класса, внешний вид экземпляра, характеристики и поведение; добавить атлас/викторину и следующий тип клеток только после проверки первого.

Не добавлять датасеты и изображения с непроверенными правами. Реальные размеры задавать по биологическим данным, а не по произвольным пикселям кропа. Принцип: один класс — одно поведение, множество вариантов внешности.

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
