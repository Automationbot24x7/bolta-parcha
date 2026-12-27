"""Build a one-page, image-only written exercise. Requires PyMuPDF."""
from pathlib import Path
import pymupdf as pdf

TASKS = [
    [("A school has a roof of area 200 square metres. In one storm, 25 mm of rain falls on the roof. Calculate the volume of rainwater in litres.", 5),
     ("One fifth of the water is lost before it reaches a tank. How much water enters the tank? Show your working.", 5)],
    [("The school uses 250 litres of water each day for its garden. Explain how you would estimate the number of days for which the stored water will last.", 5),
     ("Give two reasons why the actual number of days may differ from your estimate.", 5)],
    [("Describe a simple way to keep leaves and dust out of the tank. Explain how it works.", 5),
     ("Suggest a method to measure the amount of water in the tank without opening it. State one limitation of your method.", 5)]
]

if __name__ == "__main__":
    doc = pdf.open()
    page = doc.new_page()
    def center(y, text, size=14):
        page.insert_textbox((40,y,555,y+30), text, fontname="tibo", fontsize=size, align=1)
    center(53, "WATER AND THE ENVIRONMENT", 17)
    center(83, "Written practice paper", 13)
    page.insert_text((54,134), "Time allowed : 30 minutes", fontname="tiro", fontsize=13)
    page.insert_text((434,134), "Maximum marks : 30", fontname="tiro", fontsize=13)
    page.draw_line((54,144), (541,144), width=.7)
    center(162, "Answer all questions.", 12)
    for i,questions in enumerate(TASKS):
        y = 211 + 176*i
        page.insert_text((54,y+13), "Q"+str(i+1)+".", fontname="tibo", fontsize=13)
        for j,(prompt,marks) in enumerate(questions):
            page.insert_text((89,y+13), "("+chr(97+j)+")", fontname="tiro", fontsize=13)
            assert page.insert_textbox((115,y,505,y+78), prompt, fontsize=13, fontname="tiro", lineheight=1.31) >= 0
            page.insert_text((531,y+13), str(marks), fontname="tibo", fontsize=13)
            y += 80
    page.draw_line((54,756), (541,756), width=.7)
    center(769,"Bolta Parcha   /   Model paper",11)
    out = pdf.open()
    sheet = out.new_page()
    sheet.insert_image(sheet.rect, stream=page.get_pixmap(dpi=200,colorspace=pdf.csGRAY).tobytes("jpg", jpg_quality=90))
    out.save(Path(__file__).with_name("written-scan.pdf"),deflate=True)
