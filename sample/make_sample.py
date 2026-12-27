"""Write, typeset and 'scan' our own model paper, so that everybody can try the tool without an official paper.

All questions are our own. Like the official papers it prints every question twice, on a Hindi page and on the
English page that faces it. The result is a PDF that holds pictures only, slightly turned, grey and noisy.

  python sample/make_sample.py            needs Chrome for the typesetting, Pillow and PyMuPDF for the scan
"""
import html, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from boltaparcha.maths import mathml

M = lambda t: re.sub(r"\$([^$]+)\$", lambda m: mathml(m.group(1)).replace("<math ", '<math displaystyle="true" ', 1), t)
MATRIX = lambda a, b, c, d: rf"$\begin{{bmatrix}} {a} & {b} \\ {c} & {d} \end{{bmatrix}}$"

# number: (English, Hindi). Each side: text, options. Lines starting with "# " are statements, "|" are table rows.
Q = {
 1: (("How many digits does the number $5^5 \\times 2^8$ have ?", ["5", "6", "7", "8"]),
     ("संख्या $5^5 \\times 2^8$ में कितने अंक हैं ?", None)),
 2: (("If $\\frac{x}{y} = \\frac{3}{4}$, then what is the value of $\\frac{x^2+y^2}{x^2-y^2}$ ?", ["$-\\frac{25}{7}$", "$\\frac{25}{7}$", "$-\\frac{7}{25}$", "$\\frac{7}{25}$"]),
     ("यदि $\\frac{x}{y} = \\frac{3}{4}$ है, तो $\\frac{x^2+y^2}{x^2-y^2}$ का मान क्या है ?", None)),
 3: (("If $\\alpha$ and $\\beta$ are the roots of the equation $x^2-7x+12 = 0$, then what is $\\alpha^2+\\beta^2$ equal to ?", ["24", "25", "37", "49"]),
     ("यदि $\\alpha$ और $\\beta$ समीकरण $x^2-7x+12 = 0$ के मूल हैं, तो $\\alpha^2+\\beta^2$ किसके बराबर है ?", None)),
 4: (("What is $\\int_0^{\\frac{\\pi}{2}} \\sin^2 x \\, dx$ equal to ?", ["$\\frac{\\pi}{2}$", "$\\frac{\\pi}{4}$", "1", "$\\pi$"]),
     ("$\\int_0^{\\frac{\\pi}{2}} \\sin^2 x \\, dx$ किसके बराबर है ?", None)),
 5: (("If $A = " + MATRIX(2, 1, 5, 3)[1:-1] + "$, then what is $A^{-1}$ equal to ?", [MATRIX(3, -1, -5, 2), MATRIX(3, 1, 5, 2), MATRIX(-3, 1, 5, -2), MATRIX(2, -1, -5, 3)]),
     ("यदि $A = " + MATRIX(2, 1, 5, 3)[1:-1] + "$ है, तो $A^{-1}$ किसके बराबर है ?", None)),
 6: (("Propane burns completely in oxygen :\n$C_3H_8 + xO_2 \\rightarrow 3CO_2 + 4H_2O$\nWhat is the value of $x$ ?", ["3", "4", "5", "7"]),
     ("प्रोपेन का ऑक्सीजन में पूर्ण दहन होता है :\n$C_3H_8 + xO_2 \\rightarrow 3CO_2 + 4H_2O$\n$x$ का मान क्या है ?", None)),
 7: (("Match List I with List II and select the correct answer using the code given below the Lists :",
      ["3 4 1 2", "3 1 4 2", "2 4 1 3", "4 3 1 2"], ("List I", "(Quantity)", "List II", "(Unit)", ["Force", "Power", "Pressure", "Electric charge"], ["pascal", "coulomb", "newton", "watt"], "Code :")),
     ("सूची I को सूची II से सुमेलित कीजिए और सूचियों के नीचे दिए गए कूट का प्रयोग कर सही उत्तर चुनिए :", None,
      ("सूची I", "(राशि)", "सूची II", "(मात्रक)", ["बल", "शक्ति", "दाब", "विद्युत आवेश"], ["पास्कल", "कूलॉम", "न्यूटन", "वाट"], "कूट :"))),
 8: (("Consider the following statements about braille :\n# A braille cell usually has six dots.\n# Bharati Braille gives one common system for the scripts of India.\n# Braille was invented by Helen Keller.\nWhich of the statements given above are correct ?",
      ["1 and 2 only", "2 and 3 only", "1 and 3 only", "1, 2 and 3"]),
     ("ब्रेल के बारे में निम्नलिखित कथनों पर विचार कीजिए :\n# एक ब्रेल कोष्ठ में सामान्यतः छह बिंदु होते हैं।\n# भारती ब्रेल भारत की लिपियों के लिए एक साझी प्रणाली देती है।\n# ब्रेल का आविष्कार हेलेन केलर ने किया था।\nउपर्युक्त कथनों में से कौन-से सही हैं ?",
      ["केवल 1 और 2", "केवल 2 और 3", "केवल 1 और 3", "1, 2 और 3"])),
 9: (("Consider the following statements about the yellow tactile tiles on railway platforms :\n# Raised bars show the direction in which one can walk.\n# Raised dots warn of a danger ahead, such as the edge of the platform.\nWhich of the statements given above is/are correct ?",
      ["1 only", "2 only", "Both 1 and 2", "Neither 1 nor 2"]),
     ("रेलवे प्लेटफॉर्म पर लगी पीली स्पर्शनीय टाइलों के बारे में निम्नलिखित कथनों पर विचार कीजिए :\n# उभरी हुई पट्टियाँ चलने की दिशा दिखाती हैं।\n# उभरे हुए बिंदु आगे के खतरे, जैसे प्लेटफॉर्म के किनारे, की चेतावनी देते हैं।\nउपर्युक्त कथनों में से कौन-सा/से सही है/हैं ?",
      ["केवल 1", "केवल 2", "1 और 2 दोनों", "न तो 1, न ही 2"])),
 10: (("In which month was the share of audio books in all books lent the highest ?", ["January", "February", "March", "April"]),
      ("किस माह में उधार दी गई सभी पुस्तकों में श्रव्य पुस्तकों का अंश सबसे अधिक था ?", ["जनवरी", "फरवरी", "मार्च", "अप्रैल"])),
 11: (("How many braille books were lent in the four months together ?", ["150", "155", "160", "165"]),
      ("चारों माह में कुल मिलाकर कितनी ब्रेल पुस्तकें उधार दी गईं ?", None)),
 12: (("By what percentage did the number of audio books lent rise from January to April ?", ["40%", "45%", "50%", "60%"]),
      ("जनवरी से अप्रैल तक उधार दी गई श्रव्य पुस्तकों की संख्या में कितने प्रतिशत की वृद्धि हुई ?", None)),
 13: (("In the circuit shown, what is the current that the battery supplies ?\nSVG", ["1 A", "2 A", "3 A", "4 A"]),
      ("दिखाए गए परिपथ में बैटरी कितनी धारा देती है ?\nSVG", None)),
 14: (("If $\\tan\\theta = \\frac{5}{12}$, where $0 < \\theta < \\frac{\\pi}{2}$, then what is $\\sin\\theta + \\cos\\theta$ equal to ?", ["$\\frac{17}{13}$", "$\\frac{13}{17}$", "$\\frac{7}{13}$", "1"]),
      ("यदि $\\tan\\theta = \\frac{5}{12}$ है, जहाँ $0 < \\theta < \\frac{\\pi}{2}$, तो $\\sin\\theta + \\cos\\theta$ किसके बराबर है ?", None)),
 15: (("PARTS left the hall quietly / who had finished early / before the bell rang / the candidates", ["S Q P R", "S P Q R", "Q S R P", "R S P Q"]),
      ("PARTS left the hall quietly / who had finished early / before the bell rang / the candidates", None)),
 16: (("She has been waiting _____ ten o'clock.", ["for", "since", "from", "by"]), ("She has been waiting _____ ten o'clock.", None)),
 17: (("Through which one of the following States does the Tropic of Cancer pass ?", ["Kerala", "Punjab", "Madhya Pradesh", "Tamil Nadu"]),
      ("कर्क रेखा निम्नलिखित में से किस राज्य से होकर गुजरती है ?", ["केरल", "पंजाब", "मध्य प्रदेश", "तमिलनाडु"])),
 18: (("Statement (I) : Sound travels faster in water than in air.\nStatement (II) : Water is much harder to compress than air.", []),
      ("कथन (I) : ध्वनि वायु की अपेक्षा जल में अधिक तेज चलती है।\nकथन (II) : जल को संपीडित करना वायु की अपेक्षा बहुत कठिन है।", [])),
 19: (("Statement (I) : The Moon always shows nearly the same face to the Earth.\nStatement (II) : The Moon does not rotate on its axis.", []),
      ("कथन (I) : चंद्रमा पृथ्वी को सदैव लगभग एक ही फलक दिखाता है।\nकथन (II) : चंद्रमा अपने अक्ष पर घूर्णन नहीं करता।", [])),
 20: (("What is the next number in the sequence 2, 6, 12, 20, 30, ... ?", ["36", "40", "42", "44"]), ("अनुक्रम 2, 6, 12, 20, 30, ... में अगली संख्या क्या है ?", None)),
 21: (("If $\\log_{10} 2 = 0.3010$, then what is $\\log_{10} 5$ equal to ?", ["0.6990", "0.6090", "0.3980", "0.7990"]),
      ("यदि $\\log_{10} 2 = 0.3010$ है, तो $\\log_{10} 5$ किसके बराबर है ?", None)),
 22: (("What is the distance between the points $(-3, 4)$ and $(5, -2)$ ?", ["8", "10", "12", "14"]), ("बिंदुओं $(-3, 4)$ और $(5, -2)$ के बीच की दूरी कितनी है ?", None)),
 23: (("A sum of ₹ 8,000 is invested at 10% per annum, compounded yearly. What is the amount after 2 years ?", ["₹ 9,600", "₹ 9,680", "₹ 9,860", "₹ 9,800"]),
      ("₹ 8,000 की राशि 10% प्रति वर्ष चक्रवृद्धि ब्याज पर निवेश की जाती है, जो वार्षिक रूप से संयोजित होता है। 2 वर्ष बाद मिश्रधन कितना होगा ?", None)),
 24: (("How many kinds of disability are listed in the Rights of Persons with Disabilities Act, 2016 ?", ["7", "19", "21", "25"]),
      ("दिव्यांगजन अधिकार अधिनियम, 2016 में कितने प्रकार की दिव्यांगताएँ सूचीबद्ध हैं ?", None)),
}
KEY = "1 b, 2 a, 3 b, 4 b, 5 a, 6 c, 7 a, 8 a, 9 c, 10 b, 11 c, 12 c, 13 b, 14 a, 15 a, 16 b, 17 c, 18 a, 19 c, 20 c, 21 a, 22 b, 23 b, 24 c"

TABLE = (("Month", "Print", "Braille", "Audio"), [("January", 420, 35, 120), ("February", 380, 42, 150), ("March", 450, 38, 165), ("April", 500, 45, 180)])
TABLE_HI = (("माह", "मुद्रित", "ब्रेल", "श्रव्य"), [("जनवरी", 420, 35, 120), ("फरवरी", 380, 42, 150), ("मार्च", 450, 38, 165), ("अप्रैल", 500, 45, 180)])
BEFORE = {
 10: ("<p class='d'>For the next three (03) items :</p><p class='d n'>The table shows how many books a library lent in four months.</p>TABLE",
      "<p class='d'>आगे आने वाले तीन (03) प्रश्नांशों के लिए :</p><p class='d n'>सारणी दिखाती है कि एक पुस्तकालय ने चार महीनों में कितनी पुस्तकें उधार दीं।</p>TABLE"),
 15: ("<p class='d'>Directions : In the next item some parts of a sentence have been jumbled up. Rearrange the parts labelled P, Q, R and S to make a correct sentence.</p>",
      "<p class='d'>Directions : In the next item some parts of a sentence have been jumbled up. Rearrange the parts labelled P, Q, R and S to make a correct sentence.</p>"),
 18: ("<p class='d'>Directions : Each of the next two (02) items consists of two statements, Statement (I) and Statement (II). Examine them and select the answer using the code given below :</p>"
      "<div class='o'>(a)<span>Both statements are true and Statement (II) is the correct explanation of Statement (I)</span></div><div class='o'>(b)<span>Both statements are true but Statement (II) is not the correct explanation of Statement (I)</span></div>"
      "<div class='o'>(c)<span>Statement (I) is true but Statement (II) is false</span></div><div class='o' style='margin-bottom:4mm'>(d)<span>Statement (I) is false but Statement (II) is true</span></div>",
      "<p class='d'>निर्देश : आगे आने वाले दो (02) प्रश्नांशों में से प्रत्येक में दो कथन हैं, कथन (I) और कथन (II)। इनकी जाँच कीजिए और नीचे दिए गए कूट का प्रयोग कर उत्तर चुनिए :</p>"
      "<div class='o'>(a)<span>दोनों कथन सही हैं और कथन (II), कथन (I) की सही व्याख्या है</span></div><div class='o'>(b)<span>दोनों कथन सही हैं, किंतु कथन (II), कथन (I) की सही व्याख्या नहीं है</span></div>"
      "<div class='o'>(c)<span>कथन (I) सही है, किंतु कथन (II) गलत है</span></div><div class='o' style='margin-bottom:4mm'>(d)<span>कथन (I) गलत है, किंतु कथन (II) सही है</span></div>"),
}
PAGES = [([1, 2, 3, 4], [5, 6, 7]), ([8, 9], [10, 11, 12]), ([13, 14, 15], [16, 17, 18, 19]), ([20, 21, 22], [23, 24])]


def circuit():
    return ('<svg viewBox="0 0 270 150" width="68mm" style="display:block;margin:2mm 0 3mm" fill="none" stroke="#000" stroke-width="1.7" font-family="Century Schoolbook,Century,serif" font-size="13">'
            '<path d="M24 60V34H44M92 34h34V16h20M126 34v18h20M194 16h20v18M194 52h20V34h32v84H24V74"/><path d="M12 60h24M17 74h14" stroke-width="2.6"/>'
            '<rect x="44" y="26" width="48" height="16"/><rect x="146" y="8" width="48" height="16"/><rect x="146" y="44" width="48" height="16"/>'
            '<g fill="#000" stroke="none" text-anchor="middle"><text x="68" y="58">4 Ω</text><text x="170" y="37">6 Ω</text><text x="170" y="75">3 Ω</text><text x="58" y="73">12 V</text></g></svg>')


def item(n, side):
    en, own = Q[n][0], Q[n][side]
    text, opts = own[0], own[1] if own[1] is not None else en[1]
    out = []
    k = 0
    for line in text.split("\n"):
        if line.startswith("# "):
            k += 1; out.append(f"<div class='s'><span>{k}.</span><span>{M(line[2:])}</span></div>")
        elif line == "SVG":
            out.append(circuit())
        elif line.startswith("PARTS "):
            out.append("<p style='text-align:left'>" + " ".join(f"<span class='w'><u>{p.strip()}</u><i>({l})</i></span>" for p, l in zip(line[6:].split("/"), "PQRS")) + "</p>")
        else:
            out.append(f"<p>{M(line)}</p>")
    if len(own) > 2:
        l1, s1, l2, s2, a, b, code = own[2]
        out.append(f"<table class='m'><tr><td></td><td><i>{l1}</i><br>{s1}</td><td></td><td><i>{l2}</i><br>{s2}</td></tr>" + "".join(f"<tr><td>{x}.</td><td>{p}</td><td>{i}.</td><td>{q}</td></tr>" for i, (x, p, q) in enumerate(zip("ABCD", a, b), 1)) + "</table>")
        out.append(f"<p>{code}</p><table class='g'><tr><td></td><td>A</td><td>B</td><td>C</td><td>D</td></tr>" + "".join(f"<tr><td>({o})</td>" + "".join(f"<td>{d}</td>" for d in v.split()) + "</tr>" for o, v in zip("abcd", opts)) + "</table>")
    else:
        out += [f"<div class='o{' tall' if 'frac' in v or 'matrix' in v else ''}'>({o})<span>{M(v)}</span></div>" for o, v in zip("abcd", opts)]
    return f"<div class='q'><b>{n}.</b><div>{''.join(out)}</div></div>"


def before(n, side):
    if n not in BEFORE:
        return ""
    head, rows = (TABLE, TABLE_HI)[side]
    table = "<table class='t'><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
    return BEFORE[n][side].replace("TABLE", table)


def pages():
    cover = ("<div class='page cover'><p style='text-align:right'>MODEL PAPER</p><p>Series <b>BP</b></p><h1>GENERAL ABILITY<br>AND MATHEMATICS</h1>"
             "<p><b>Time Allowed : Thirty Minutes &nbsp;&nbsp;&nbsp;&nbsp; Maximum Marks : 48</b></p><div class='box'><b>This paper was written for the project Bolta Parcha.<br>It is not an official question paper.</b></div>"
             "<ol><li>This paper has 24 items. Each item is printed in Hindi and in English.</li><li>Each item has four responses. Select the one that you consider the best.</li><li>All items carry equal marks.</li>"
             "<li>For each wrong answer, one-third of the marks given to that item is taken off.</li></ol></div>")
    out, no = [cover], 2
    for left, right in PAGES:
        for side in (1, 0):
            col = lambda ns: "<div>" + "".join(before(n, side) + item(n, side) for n in ns) + "</div>"
            out.append(f"<div class='page{' hi' if side else ''}'><div class='cols'>{col(left)}{col(right)}</div><div class='foot'><span>BP-MODEL-1</span><b>( {no} )</b><span></span></div></div>")
            no += 1
    return "\n".join(out)


def scan(pdf, out, dpi=200, seed=7):
    """Print to paper and scan again, more or less: a small turn, uneven light, grain, soft edges, JPEG."""
    import io
    import numpy as np, pymupdf
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(seed)
    doc, new = pymupdf.open(pdf), pymupdf.open()
    raw = [Image.frombytes("L", (p.width, p.height), p.samples) for p in (pg.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY) for pg in doc)]
    for i, img in enumerate(raw):
        w, h = img.size
        a = np.asarray(img.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float32)
        back = np.asarray(raw[i ^ 1 if (i ^ 1) < len(raw) else i].transpose(Image.FLIP_LEFT_RIGHT).filter(ImageFilter.GaussianBlur(3)), dtype=np.float32)
        a = a * 0.86 + 22 - (255 - back) * 0.035                                        # ink is grey, the back of the sheet shines through
        y, x = np.mgrid[0:h, 0:w]
        a += 7 * np.sin(x / w * 2.2 + i) + 6 * np.cos(y / h * 2.6 + i)                     # uneven light
        grain = np.asarray(Image.fromarray((rng.normal(128, 40, (h // 2, w // 2))).clip(0, 255).astype(np.uint8)).resize((w, h), Image.BILINEAR), dtype=np.float32) - 128
        a += grain * 0.09 + rng.normal(0, 2.4, (h, w))
        img = Image.fromarray(a.clip(0, 255).astype(np.uint8)).rotate(float(rng.uniform(-0.7, 0.7)), Image.BICUBIC, fillcolor=226)
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=62)
        page = new.new_page(width=595.3, height=841.9)
        page.insert_image(page.rect, stream=buf.getvalue())
    new.set_metadata({"title": "Model paper for Bolta Parcha (not an official paper)"})
    new.save(out, deflate=True)
    print(out, len(new), "pages,", os.path.getsize(out) // 1024, "KB")


def main():
    doc = open(os.path.join(HERE, "paper.html"), encoding="utf-8").read().replace("<!--PAGES-->", pages())
    tmp = tempfile.mkdtemp()
    src, pdf = os.path.join(tmp, "paper.html"), os.path.join(tmp, "paper.pdf")
    open(src, "w", encoding="utf-8").write(doc)
    chrome = os.environ.get("CHROME") or next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", "/usr/bin/chromium") if os.path.exists(p))
    subprocess.run([chrome, "--headless=new", "--disable-gpu", f"--user-data-dir={os.path.join(tmp, 'profile')}", "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file:///" + src.replace("\\", "/")], check=True, capture_output=True, timeout=90)
    scan(pdf, os.path.join(HERE, "model-paper-scan.pdf"))
    open(os.path.join(HERE, "answer-key.txt"), "w", encoding="utf-8", newline="\n").write(KEY + "\n")


if __name__ == "__main__":
    main()
