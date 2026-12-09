# Cours d'arabe : le verbe (conjugaison) et le petit mot (prépositions). Toutes les formes sont générées.
FA, KA, DA, SU, SH = "\u064e", "\u0650", "\u064f", "\u0652", "\u0651"
PRON = [("🧑", "هُوَ", "il"), ("🧑🧑", "هُمَا", "eux deux"), ("🧑🧑🧑", "هُمْ", "ils"), ("👧", "هِيَ", "elle"),
        ("👧👧", "هُمَا", "elles deux"), ("👧👧👧", "هُنَّ", "elles"), ("👉🧑", "أَنْتَ", "tu"),
        ("👉🧑👧", "أَنْتُمَا", "vous deux"), ("👉🧑🧑🧑", "أَنْتُمْ", "vous"), ("👉👧", "أَنْتِ", "tu (f)"),
        ("👉👧👧👧", "أَنْتُنَّ", "vous (f)"), ("🙂", "أَنَا", "je"), ("👨‍👩‍👧‍👦", "نَحْنُ", "nous")]
VERBS = [("ك", "ت", "ب", DA, "écrire"), ("ف", "ت", "ح", FA, "ouvrir"), ("د", "ر", "س", DA, "étudier")]

def past(a, b, c):
    s = a + FA + b + FA + c
    return [s + FA, s + FA + "ا", s + DA + "وا", s + FA + "ت" + SU, s + FA + "ت" + FA + "ا", s + SU + "ن" + FA,
            s + SU + "ت" + FA, s + SU + "ت" + DA + "م" + FA + "ا", s + SU + "ت" + DA + "م" + SU, s + SU + "ت" + KA,
            s + SU + "ت" + DA + "ن" + SH + FA, s + SU + "ت" + DA, s + SU + "ن" + FA + "ا"]

def present(a, b, c, v):
    core = a + SU + b + v + c
    pre = ["ي", "ي", "ي", "ت", "ت", "ي", "ت", "ت", "ت", "ت", "ت", "أ", "ن"]
    dual = FA + "ا" + "ن" + KA
    end = [DA, dual, DA + "و" + "ن" + FA, DA, dual, SU + "ن" + FA, DA, dual, DA + "و" + "ن" + FA,
           KA + "ي" + "ن" + FA, SU + "ن" + FA, DA, DA]
    return [p + FA + core + e for p, e in zip(pre, end)]

def imperative(a, b, c, v):
    core = "ا" + (DA if v == DA else KA) + a + SU + b + v + c
    ends = {6: SU, 7: FA + "ا", 8: DA + "وا", 9: KA + "ي", 10: SU + "ن" + FA}
    return [core + ends[i] if i in ends else None for i in range(13)]

def forms(v):
    a, b, c, vow, _ = v
    return {"Passé": past(a, b, c), "Présent": present(a, b, c, vow), "Impératif": imperative(a, b, c, vow)}

def rows(idx, answers, fr_extra=""):
    """Lignes d'exercice : 3 propositions, la bonne place tourne."""
    ids = [i for i, x in enumerate(answers) if x]
    out = []
    for k, i in enumerate(ids):
        wrong = [answers[j] for j in ids if answers[j] != answers[i]]
        d = [wrong[(k + 1) % len(wrong)], wrong[(k + 3) % len(wrong)]]
        if d[0] == d[1]: d[1] = wrong[(k + 2) % len(wrong)]
        ch = d[:]; ch.insert(k % 3, answers[i])
        out.append({"a": PRON[i][0], "b": PRON[i][1], "c": PRON[i][2] + fr_extra, "answer": answers[i], "choices": ch})
    return out

def table(head, trs):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in trs)
    return f'<div class="tw"><table class="tb"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'

def ar(x): return f'<span class="ar">{x}</span>'

def verbe():
    m = forms(VERBS[0])
    full = table(["Logo", "الضمير", "Traduction", "الماضي", "المضارع", "الأمر"],
                 [[PRON[i][0], ar(PRON[i][1]), PRON[i][2], ar(m["Passé"][i]), ar(m["Présent"][i]), ar(m["Impératif"][i] or "—")] for i in range(13)])
    pron = table(["Logo", "الضمير", "Traduction"], [[p[0], ar(p[1]), p[2]] for p in PRON])
    screens = [
        ("Le verbe dit une action", f"<p>Le <b>verbe</b> (الفِعْل) dit ce que quelqu’un fait : {ar('كَتَبَ')} <small>(il a écrit)</small>, {ar('فَتَحَ')} <small>(il a ouvert)</small>.</p><p>Il porte toujours une idée de <b>temps</b>. Tu vas apprendre à le conjuguer.</p>"),
        ("3 temps à connaître", f"<p>En arabe, un verbe se conjugue en trois formes :</p><ul><li><b>الماضي</b> : le passé, l’action est finie. {ar('كَتَبَ')}</li><li><b>المضارع</b> : le présent. {ar('يَكْتُبُ')}</li><li><b>الأمر</b> : l’ordre (impératif). {ar('اُكْتُبْ')}</li></ul>"),
        ("Les pronoms : qui fait l’action ?", "<p>Chaque personne a son pronom (الضمير). Retiens-les avec leurs petits logos :</p>" + pron),
        ("Le passé : on ajoute à la fin", f"<p>On part de {ar('كَتَبَ')} et on change <b>la fin</b> du verbe selon la personne : {ar('كَتَبْتُ')} (j’ai écrit), {ar('كَتَبُوا')} (ils ont écrit).</p><p>Astuce : <b>ـتُ</b> = je, <b>ـتَ</b> = tu, <b>ـنَا</b> = nous, <b>ـُوا</b> = ils.</p>"),
        ("Le présent : on ajoute au début et à la fin", f"<p>Au présent, une lettre est ajoutée au <b>début</b> : <b>ي</b> (il, ils), <b>ت</b> (elle, tu, vous), <b>أ</b> (je), <b>ن</b> (nous).</p><p>Exemples : {ar('يَكْتُبُ')} · {ar('تَكْتُبُ')} · {ar('أَكْتُبُ')} · {ar('نَكْتُبُ')}</p>"),
        ("L’impératif : seulement « tu » et « vous »", "<p>On donne un ordre seulement à la personne en face de soi : <b>tu</b>, <b>vous deux</b>, <b>vous</b>, <b>tu (f)</b>, <b>vous (f)</b>.</p><p>Pas d’impératif pour il, elle, je, nous.</p>"),
        ("Le tableau complet : le verbe « écrire »", "<p>Voici le modèle à retenir. Observe comment la fin change.</p>" + full)]
    screens.append(("Joue pour t’entraîner", "<p>Entraîne-toi à conjuguer avec le jeu :</p><p><a class=\"btn\" href=\"/arabe/jeux/conj\">🔄 Jouer : la conjugaison</a></p>"))
    ex = []
    for v in VERBS:
        for t, f in forms(v).items():
            ex.append({"group": f"{ar('')}".replace('<span class="ar"></span>', '') + v[0] + v[1] + v[2], "title": f"{t} : {v[4]}", "verb": f"{v[0]}{v[1]}{v[2]}", "rows": rows(0, f)})
    return {"kind": "verbe", "title": "Le verbe", "ar": "فِعْل", "color": "#0f6b57", "screens": screens, "ex": ex,
            "groups": [f"{v[0]}{v[1]}{v[2]}" for v in VERBS]}

SUFF = ["هِ", "هِمَا", "هِمْ", "هَا", "هِمَا", "هِنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ", "ي", "نَا"]
def prep_forms(p):
    base = {"فِي": ["فِي" + s for s in ["هِ", "هِمَا", "هِمْ", "هَا", "هِمَا", "هِنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ", "يَّ", "نَا"]],
            "مِنْ": ["مِنْ" + s for s in ["هُ", "هُمَا", "هُمْ", "هَا", "هُمَا", "هُنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ"]] + ["مِنِّي", "مِنَّا"],
            "إِلَى": ["إِلَيْ" + s for s in ["هِ", "هِمَا", "هِمْ", "هَا", "هِمَا", "هِنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ"]] + ["إِلَيَّ", "إِلَيْنَا"],
            "عَلَى": ["عَلَيْ" + s for s in ["هِ", "هِمَا", "هِمْ", "هَا", "هِمَا", "هِنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ"]] + ["عَلَيَّ", "عَلَيْنَا"],
            "لِ": ["لَ" + s for s in ["هُ", "هُمَا", "هُمْ", "هَا", "هُمَا", "هُنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ"]] + ["لِي", "لَنَا"],
            "بِ": ["بِ" + x for x in ["هِ", "هِمَا", "هِمْ", "هَا", "هِمَا", "هِنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ", "ي", "نَا"]],
            "عَنْ": ["عَنْ" + x for x in ["هُ", "هُمَا", "هُمْ", "هَا", "هُمَا", "هُنَّ", "كَ", "كِ", "كُمَا", "كُمْ", "كُنَّ"]] + ["عَنِّي", "عَنَّا"]}
    return base[p]

PREPS = [("فِي", "dans, en", "فِي الْبَيْتِ", "dans la maison"), ("مِنْ", "de, depuis", "مِنَ الْمَسْجِدِ", "de la mosquée"),
         ("إِلَى", "vers, à", "إِلَى الْمَدْرَسَةِ", "vers l’école"), ("عَلَى", "sur", "عَلَى الطَّاوِلَةِ", "sur la table"),
         ("عَنْ", "de, au sujet de", "عَنِ الدَّرْسِ", "au sujet du cours"), ("بِ", "avec, par, dans", "بِالْقَلَمِ", "avec le stylo"),
         ("لِ", "pour, à", "لِلْمُعَلِّمِ", "pour le professeur"), ("كَ", "comme", "كَالْقَمَرِ", "comme la lune")]
KIT = ["كِتَابُهُ", "كِتَابُهُمَا", "كِتَابُهُمْ", "كِتَابُهَا", "كِتَابُهُمَا", "كِتَابُهُنَّ", "كِتَابُكَ", "كِتَابُكِ", "كِتَابُكُمَا", "كِتَابُكُمْ", "كِتَابُكُنَّ", "كِتَابِي", "كِتَابُنَا"]
QCM = [("🏠", "dans la maison", ["فِي الْبَيْتِ", "عَلَى الْبَيْتِ", "إِلَى الْبَيْتِ"]), ("🪑", "sur la table", ["عَلَى الطَّاوِلَةِ", "فِي الطَّاوِلَةِ", "مِنَ الطَّاوِلَةِ"]),
       ("🏫", "vers l’école", ["إِلَى الْمَدْرَسَةِ", "مِنَ الْمَدْرَسَةِ", "عَنِ الْمَدْرَسَةِ"]), ("🕌", "de la mosquée (je viens)", ["مِنَ الْمَسْجِدِ", "إِلَى الْمَسْجِدِ", "فِي الْمَسْجِدِ"]),
       ("✏️", "avec le stylo", ["بِالْقَلَمِ", "عَلَى الْقَلَمِ", "مِنَ الْقَلَمِ"]), ("👨‍🏫", "pour le professeur", ["لِلْمُعَلِّمِ", "مِنَ الْمُعَلِّمِ", "عَنِ الْمُعَلِّمِ"])]

def harf():
    pt = table(["Préposition", "Sens", "Exemple"], [[ar(p[0]), p[1], ar(p[2]) + f" <small>({p[3]})</small>"] for p in PREPS])
    kit = table(["Logo", "الضمير", "كِتَاب + pronom"], [[PRON[i][0], ar(PRON[i][1]), ar(KIT[i])] for i in range(13)])
    fi = prep_forms("فِي")
    screens = [
        ("Le petit mot relie les mots", f"<p>Le <b>petit mot</b> (الحَرْف) ne dit ni une chose ni une action : il <b>relie</b> les mots. {ar('فِي')}, {ar('مِنْ')}, {ar('عَلَى')}…</p><p>Aujourd’hui : les prépositions, <b>حُرُوفُ الجَرِّ</b>.</p>"),
        ("Les prépositions principales", "<p>Apprends ces 8 petits mots :</p>" + pt),
        ("Après la préposition : la Kasra", f"<p>Le nom qui suit une préposition se termine par une <b>Kasra</b> (ـِ) :</p><p>{ar('الْبَيْتُ')} → {ar('فِي الْبَيْتِ')}</p><p>Regarde la dernière lettre : elle change de voyelle.</p>"),
        ("Avec un pronom attaché", "<p class=\"ar\" style=\"font-size:24px\">ضمير متصل بحرف جرّ يدلّ على الشخص الذي يعود إليه الكلام.</p><p>(Pronom attaché à une préposition indiquant la personne dont on parle.)</p>" + table(["Logo", "الضمير", "حَرْفُ جَرّ"], [[PRON[i][0], ar(PRON[i][1]), ar(sf + "……………")] for i, sf in zip([0, 1, 2, 3, 4, 5, 6, 9, 7, 8, 10, 11, 12], ["ـهُ", "ـهُمَا", "ـهُمْ", "ـهَا", "ـهُمَا", "ـهُنَّ", "ـكَ", "ـكِ", "ـكُمَا", "ـكُمْ", "ـكُنَّ", "ـي", "ـنَا"])])),
        ("La préposition « فِي » avec les pronoms", "<p>Même principe avec la préposition :</p>" + table(["Logo", "الضمير", "فِي + pronom"], [[PRON[i][0], ar(PRON[i][1]), ar(fi[i])] for i in range(13)]))]
    screens.append(("Joue pour t’entraîner", "<p>Entraîne-toi aux prépositions avec le jeu :</p><p><a class=\"btn\" href=\"/arabe/jeux/jarr\">🧩 Jouer : les prépositions</a></p>"))
    ex = [{"group": "qcm", "title": "Choisis le bon petit mot", "rows": [{"a": q[0], "b": q[1], "c": "", "answer": q[2][0], "choices": q[2][1:2] + q[2][:1] + q[2][2:] if i % 2 else q[2]} for i, q in enumerate(QCM)]},
          {"group": "بِ", "title": "بِ + pronom", "rows": rows(0, prep_forms("بِ"))}]
    for p in ["فِي", "مِنْ", "إِلَى", "عَلَى", "لِ", "عَنْ"]:
        ex.append({"group": p, "title": f"{p} + pronom", "rows": rows(0, prep_forms(p))})
    return {"kind": "harf", "title": "Le petit mot : les prépositions", "ar": "حُرُوفُ الجَرِّ", "color": "#e08a00", "screens": screens, "ex": ex,
            "groups": ["qcm", "livre", "فِي", "مِنْ", "إِلَى", "عَلَى", "لِ"]}

def _sec(fr, ar_t, d_fr, d_ar, ex=None, extra=""):
    h = f"<p>{d_fr}</p><p class=\"ar\" style=\"font-size:24px\">{d_ar}</p>"
    if ex: h += "<p><b>Exemples</b> · <span class=\"ar\" style=\"font-size:22px\">أَمْثِلَةٌ</span></p>" + table(["Arabe", "Français"], [[ar(a), b] for a, b in ex])
    return (f"{fr} · {ar_t}", h + extra)

def _q(a, b, c, ans, wrong, k):
    ch = list(wrong); ch.insert(k % (len(wrong) + 1), ans)
    return {"a": a, "b": b, "c": c, "answer": ans, "choices": ch}

def _two(title, items, labels, emoji):
    return {"group": title, "title": title, "rows": [_q(emoji, w, "", lab, [x for x in labels if x != lab], k) for k, (w, lab) in enumerate(items)]}

def nom():
    kit = table(["Logo", "الضمير", "كِتَاب + pronom"], [[PRON[i][0], ar(PRON[i][1]), ar(KIT[i])] for i in range(13)])
    screens = [
        _sec("Définition du nom", "تَعْرِيفُ الِاسْمِ", "Le nom est un mot qui désigne une personne, un animal, une chose, un lieu ou une idée. Il n’est pas associé à un temps.",
             "الِاسْمُ هُوَ كَلِمَةٌ تَدُلُّ عَلَى إِنْسَانٍ أَوْ حَيَوَانٍ أَوْ شَيْءٍ أَوْ مَكَانٍ أَوْ مَعْنًى، وَلَا تَرْتَبِطُ بِزَمَنٍ.",
             [("رَجُلٌ", "un homme"), ("امْرَأَةٌ", "une femme"), ("طِفْلٌ", "un enfant"), ("كِتَابٌ", "un livre"), ("مَدْرَسَةٌ", "une école"), ("مَكَّةُ", "La Mecque"), ("عِلْمٌ", "une science")]),
        _sec("Les catégories du nom", "أَقْسَامُ الِاسْمِ", "Le nom se divise en plusieurs catégories.", "يَنْقَسِمُ الِاسْمُ إِلَى عِدَّةِ أَقْسَامٍ:",
             extra="<ul><li>" + ar("مَعْرِفَةٍ وَنَكِرَةٍ") + " : nom défini et nom indéfini.</li><li>" + ar("مُذَكَّرٍ وَمُؤَنَّثٍ") + " : nom masculin et nom féminin.</li><li>" + ar("مُفْرَدٍ وَمُثَنًّى وَجَمْعٍ") + " : singulier, duel et pluriel.</li><li>" + ar("اسْمٍ شَمْسِيٍّ وَاسْمٍ قَمَرِيٍّ") + " : nom solaire et nom lunaire.</li></ul>"),
        _sec("Le nom défini", "الِاسْمُ الْمَعْرِفَةُ", "Le nom défini désigne une personne ou une chose connue et déterminée.", "الِاسْمُ الْمَعْرِفَةُ يَدُلُّ عَلَى شَخْصٍ أَوْ شَيْءٍ مَعْلُومٍ وَمُحَدَّدٍ.",
             [("الْكِتَابُ", "le livre"), ("الْمَسْجِدُ", "la mosquée"), ("الطَّالِبُ", "l’élève"), ("الرَّجُلُ", "l’homme")]),
        _sec("Le nom indéfini", "الِاسْمُ النَّكِرَةُ", "Le nom indéfini désigne une personne ou une chose non déterminée.", "الِاسْمُ النَّكِرَةُ يَدُلُّ عَلَى شَخْصٍ أَوْ شَيْءٍ غَيْرِ مُحَدَّدٍ.",
             [("كِتَابٌ", "un livre"), ("مَسْجِدٌ", "une mosquée"), ("طَالِبٌ", "un élève"), ("رَجُلٌ", "un homme")]),
        _sec("Le nom masculin", "الِاسْمُ الْمُذَكَّرُ", "Le nom masculin désigne un être de sexe masculin ou un nom considéré comme masculin en arabe.", "الِاسْمُ الْمُذَكَّرُ هُوَ مَا دَلَّ عَلَى ذَكَرٍ أَوْ عُدَّ مُذَكَّرًا فِي اللُّغَةِ الْعَرَبِيَّةِ.",
             [("رَجُلٌ", "un homme"), ("وَلَدٌ", "un garçon"), ("طَالِبٌ", "un élève"), ("مُعَلِّمٌ", "un enseignant")]),
        _sec("Le nom féminin", "الِاسْمُ الْمُؤَنَّثُ", "Le nom féminin désigne un être de sexe féminin ou un nom considéré comme féminin en arabe.", "الِاسْمُ الْمُؤَنَّثُ هُوَ مَا دَلَّ عَلَى أُنْثَى أَوْ عُدَّ مُؤَنَّثًا فِي اللُّغَةِ الْعَرَبِيَّةِ.",
             [("امْرَأَةٌ", "une femme"), ("بِنْتٌ", "une fille"), ("طَالِبَةٌ", "une élève"), ("مُعَلِّمَةٌ", "une enseignante")]),
        _sec("Le singulier", "الْمُفْرَدُ", "Le singulier désigne une seule personne, un seul animal ou une seule chose.", "الْمُفْرَدُ هُوَ مَا دَلَّ عَلَى وَاحِدٍ.",
             [("كِتَابٌ", "un livre"), ("قَلَمٌ", "un stylo"), ("طَالِبٌ", "un élève"), ("مُعَلِّمٌ", "un enseignant")]),
        _sec("Le duel", "الْمُثَنَّى", "Le duel désigne deux personnes, deux animaux ou deux choses.", "الْمُثَنَّى هُوَ مَا دَلَّ عَلَى اثْنَيْنِ.",
             [("كِتَابَانِ", "deux livres"), ("قَلَمَانِ", "deux stylos"), ("طَالِبَانِ", "deux élèves"), ("مُعَلِّمَانِ", "deux enseignants")]),
        _sec("Le pluriel", "الْجَمْعُ", "Le pluriel désigne trois personnes, animaux ou choses ou plus.", "الْجَمْعُ هُوَ مَا دَلَّ عَلَى ثَلَاثَةٍ فَأَكْثَرَ.",
             [("كُتُبٌ", "des livres"), ("أَقْلَامٌ", "des stylos"), ("طُلَّابٌ", "des élèves"), ("مُعَلِّمُونَ", "des enseignants")]),
        _sec("Le nom solaire", "الِاسْمُ الشَّمْسِيُّ", "Le nom solaire commence par une lettre solaire. Dans ce cas, le « ل » de l’article « ال » ne se prononce pas.", "الِاسْمُ الشَّمْسِيُّ هُوَ الِاسْمُ الَّذِي يَبْدَأُ بِحَرْفٍ شَمْسِيٍّ، وَعِنْدَ دُخُولِ «ال» عَلَيْهِ لَا تُنْطَقُ اللَّامُ.",
             [("الشَّمْسُ", "le soleil"), ("الطَّالِبُ", "l’élève"), ("الرَّجُلُ", "l’homme"), ("النَّجْمُ", "l’étoile")]),
        _sec("Le nom lunaire", "الِاسْمُ الْقَمَرِيُّ", "Le nom lunaire commence par une lettre lunaire. Dans ce cas, le « ل » de l’article « ال » se prononce.", "الِاسْمُ الْقَمَرِيُّ هُوَ الِاسْمُ الَّذِي يَبْدَأُ بِحَرْفٍ قَمَرِيٍّ، وَعِنْدَ دُخُولِ «ال» عَلَيْهِ تُنْطَقُ اللَّامُ.",
             [("الْقَمَرُ", "la lune"), ("الْكِتَابُ", "le livre"), ("الْمَسْجِدُ", "la mosquée"), ("الْبَيْتُ", "la maison")]),
        _sec("La possession", "الْمِلْكِيَّةُ (الْإِضَافَةُ)", "La possession exprime l’appartenance d’une chose à une personne ou à une autre chose.", "الْمِلْكِيَّةُ أَوِ الْإِضَافَةُ هِيَ نِسْبَةُ شَيْءٍ إِلَى صَاحِبِهِ أَوْ إِلَى شَيْءٍ آخَرَ.",
             [("كِتَابِي", "mon livre"), ("قَلَمِي", "mon stylo"), ("كِتَابُ الطَّالِبِ", "le livre de l’élève"), ("بَيْتُ الْمُعَلِّمِ", "la maison de l’enseignant")],
             "<p>Avec un pronom attaché, par exemple sur <b>كِتَاب</b> :</p>" + kit)]
    DI, MF, SDP, SL = ["Défini", "Indéfini"], ["Masculin", "Féminin"], ["Singulier", "Duel", "Pluriel"], ["Solaire", "Lunaire"]
    ex = [_two("Défini ou indéfini ?", [("الْكِتَابُ", "Défini"), ("مَسْجِدٌ", "Indéfini"), ("الطَّالِبُ", "Défini"), ("رَجُلٌ", "Indéfini"), ("الْبَيْتُ", "Défini"), ("طَالِبٌ", "Indéfini")], DI, "📘"),
          _two("Masculin ou féminin ?", [("رَجُلٌ", "Masculin"), ("امْرَأَةٌ", "Féminin"), ("بِنْتٌ", "Féminin"), ("مُعَلِّمٌ", "Masculin"), ("طَالِبَةٌ", "Féminin"), ("وَلَدٌ", "Masculin"), ("مُعَلِّمَةٌ", "Féminin")], MF, "🚻"),
          _two("Singulier, duel ou pluriel ?", [("كِتَابٌ", "Singulier"), ("قَلَمَانِ", "Duel"), ("كُتُبٌ", "Pluriel"), ("طَالِبَانِ", "Duel"), ("مُعَلِّمُونَ", "Pluriel"), ("أَقْلَامٌ", "Pluriel"), ("قَلَمٌ", "Singulier")], SDP, "🔢"),
          _two("Solaire ou lunaire ?", [("الشَّمْسُ", "Solaire"), ("الْقَمَرُ", "Lunaire"), ("الرَّجُلُ", "Solaire"), ("الْكِتَابُ", "Lunaire"), ("النَّجْمُ", "Solaire"), ("الْبَيْتُ", "Lunaire"), ("الطَّالِبُ", "Solaire")], SL, "🌞"),
          {"group": "trad", "title": "Traduis en arabe", "rows": [_q("🔤", "", f, a, w, k) for k, (f, a, w) in enumerate([
              ("un livre", "كِتَابٌ", ["كِتَابَانِ", "كُتُبٌ"]), ("deux stylos", "قَلَمَانِ", ["قَلَمٌ", "أَقْلَامٌ"]), ("des élèves", "طُلَّابٌ", ["طَالِبٌ", "طَالِبَانِ"]),
              ("une école", "مَدْرَسَةٌ", ["مَسْجِدٌ", "مَكَّةُ"]), ("l’homme", "الرَّجُلُ", ["رَجُلٌ", "وَلَدٌ"]), ("une enseignante", "مُعَلِّمَةٌ", ["مُعَلِّمٌ", "طَالِبَةٌ"])])]},
          {"group": "poss", "title": "La possession", "rows": [_q("🏠", "", f, a, w, k) for k, (f, a, w) in enumerate([
              ("mon livre", "كِتَابِي", ["كِتَابُهُ", "كِتَابُنَا"]), ("mon stylo", "قَلَمِي", ["قَلَمُكَ", "قَلَمُنَا"]),
              ("le livre de l’élève", "كِتَابُ الطَّالِبِ", ["الْكِتَابُ طَالِبٌ", "كِتَابٌ الطَّالِبُ"]), ("la maison de l’enseignant", "بَيْتُ الْمُعَلِّمِ", ["بَيْتٌ مُعَلِّمٌ", "الْبَيْتُ الْمُعَلِّمُ"])])]},
          {"group": "livre", "title": "Pronoms sur « livre » كِتَاب", "rows": rows(0, KIT)}]
    return {"kind": "nom", "title": "Le nom", "ar": "اِسْم", "color": "#2f7de1", "screens": screens, "ex": ex, "groups": []}

def levels():
    """10 niveaux, du plus facile au plus difficile (un niveau débloqué par semaine)."""
    N, V, H = nom()["ex"], verbe()["ex"], harf()["ex"]
    rec = _two("rec", [("كِتَابٌ", "Nom"), ("كَتَبَ", "Verbe"), ("فِي", "Petit mot"), ("مَدْرَسَةٌ", "Nom"), ("فَتَحَ", "Verbe"),
                       ("مِنْ", "Petit mot"), ("طَالِبٌ", "Nom"), ("يَدْرُسُ", "Verbe"), ("عَلَى", "Petit mot"), ("دَخَلَ", "Verbe")], ["Nom", "Verbe", "Petit mot"], "🧩")["rows"]
    L = [("Reconnaître les 3 sortes de mots", rec[:8]), ("Nom défini ou indéfini", N[0]["rows"]), ("Masculin ou féminin", N[1]["rows"]),
         ("Singulier, duel ou pluriel", N[2]["rows"]), ("Nom solaire ou lunaire", N[3]["rows"]),
         ("Traduire et choisir la préposition", N[4]["rows"] + H[0]["rows"]), ("Le verbe au passé", V[0]["rows"][:8]),
         ("Le verbe au présent", V[4]["rows"][:8]), ("Impératif et prépositions", V[2]["rows"] + H[2]["rows"][:5]),
         ("Défi final", N[5]["rows"] + N[6]["rows"][:4] + V[6]["rows"][:4] + V[7]["rows"][:3] + H[3]["rows"][:3])]
    return [{"n": i + 1, "title": t, "rows": r} for i, (t, r) in enumerate(L)]

COURS = {"nom": nom, "verbe": verbe, "harf": harf}
