/* Typical class morphology, not specimen-level findings.
 * Sources: ICSH (2015), doi:10.1111/ijlh.12327;
 * Duke Pathology, Hematopoietic System, normal blood smear.
 */
const CellAtlasMorphology = {
  profiles: Object.freeze({
    neutrophil: Object.freeze({
      nucleus:
        "У зрелой сегментоядерной клетки ядро обычно состоит из нескольких долей, соединённых тонкими перемычками.",
      cytoplasm: "Светлая цитоплазма с мелкой, слабозаметной зернистостью.",
      clue: "Ищите сочетание сегментации ядра и мелких гранул, а не только количество долей.",
      caution: "У палочкоядерных форм ядро не разделено на сегменты.",
    }),
    eosinophil: Object.freeze({
      nucleus: "Ядро часто имеет две выраженные доли.",
      cytoplasm:
        "Много крупных, относительно однотипных гранул, обычно оранжево-красных при стандартной окраске.",
      clue: "Крупная яркая зернистость особенно полезна для отличия от нейтрофила.",
      caution: "Оттенок гранул зависит от окраски и качества снимка; долей может быть больше двух.",
    }),
    basophil: Object.freeze({
      nucleus: "Контуры ядра могут быть частично скрыты гранулами.",
      cytoplasm: "Крупные тёмно-фиолетовые гранулы неодинаковой формы и распределения.",
      clue: "Обратите внимание на тёмную зернистость, которая может перекрывать ядро.",
      caution: "Часть гранул может исчезать при приготовлении мазка.",
    }),
    lymphocyte: Object.freeze({
      nucleus: "У малого лимфоцита ядро обычно округлое и плотно окрашенное.",
      cytoplasm: "Часто виден узкий ободок цитоплазмы; у крупных лимфоцитов он бывает шире.",
      clue: "Оцените соотношение ядра и цитоплазмы вместе с характером хроматина.",
      caution: "По обычному снимку нельзя надёжно определить B-, T- или NK-подтип.",
    }),
    monocyte: Object.freeze({
      nucleus:
        "Ядро часто имеет неровный, складчатый или почковидный контур; хроматин менее плотный.",
      cytoplasm:
        "Относительно обильная серо-голубая цитоплазма; возможны вакуоли и мелкая зернистость.",
      clue: "Сопоставляйте складчатость ядра, структуру хроматина и количество цитоплазмы.",
      caution: "Размеры клеток перекрываются, а форма ядра вариабельна.",
    }),
  }),
  explain(expected, chosen) {
    if (!Object.hasOwn(this.profiles, expected) || !Object.hasOwn(this.profiles, chosen))
      throw Error("Unknown morphology class");
    return {
      expected: this.profiles[expected],
      contrast: expected === chosen ? null : this.profiles[chosen],
    };
  },
};
if (typeof module !== "undefined" && module.exports) module.exports = CellAtlasMorphology;
