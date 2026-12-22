import cv2
import numpy as np
import mss
import time
from pathlib import Path

# Ścieżka do folderu z szablonami (tam gdzie leży skrypt)
SCRIPT_DIR = Path(__file__).resolve().parent

# Lista wszystkich Twoich szablonów z bota
TEMPLATES = [
    "template_rebirth_ready.png",
    "template_retreat.png",
    "template_enter_tower.png",
    "template_continue_climb.png",
    "template_rebirth.png",
    "template_confirm.png",
    "template_defeat_dismiss.png",
    "template_robux_warning.png",
    "template_robux_x.png",
    "template_milestones.png",
    "template_claim_all.png",
    "template_reconnect.png",
    "template_enter_tower_alt.png"
]

def main():
    print("=== BŁYSKAWICZNY KREATOR SZABLONÓW ===")
    for i, name in enumerate(TEMPLATES):
        print(f"[{i+1}] {name}")
    
    choice = input("\nWpisz numer szablonu, który chcesz zaktualizować (lub 'q' aby wyjść): ")
    if choice.lower() == 'q':
        return
        
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(TEMPLATES):
            print("Błędny numer. Zamykam.")
            return
        target_file = TEMPLATES[idx]
    except ValueError:
        print("To nie jest liczba. Zamykam.")
        return

    print(f"\n[AKCJA] Za 3 sekundy zrobię zrzut ekranu.")
    print("Otwórz grę i upewnij się, że widać to, co chcesz wyciąć!")
    
    # Odliczanie, żebyś zdążył kliknąć w okno gry
    for i in range(3, 0, -1):
        print(f"... {i}")
        time.sleep(1)

    # Robimy zdjęcie ekranu (dokładnie tak, jak widzi to Twój bot)
    with mss.mss() as sct:
        monitor = sct.monitors[1]
        shot = sct.grab(monitor)
        img = np.array(shot)
        img_bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
    print("\n>>> Zaznacz myszką obszar. Nacisnij ENTER lub SPACJĘ, aby zapisać. Naciśnij C, aby anulować. <<<")
    
    # Otwiera okno z podglądem i możliwością zaznaczania
    roi = cv2.selectROI("Kreator Szablonow (Wcisnij ENTER zeby zapisac)", img_bgr, showCrosshair=True, fromCenter=False)
    cv2.destroyAllWindows()
    
    # roi zwraca tuplę: (x, y, szerokość, wysokość)
    if roi != (0, 0, 0, 0):
        x, y, w, h = roi
        cropped_img = img_bgr[y:y+h, x:x+w]
        
        save_path = SCRIPT_DIR / target_file
        cv2.imwrite(str(save_path), cropped_img)
        print(f"\n[SUKCES] Nowy szablon nadpisany i gotowy do pracy: {target_file}")
        print(f"Zapisano w rozmiarze: {w}x{h} pikseli.")
    else:
        print("\n[ANULOWANO] Nie zaznaczono żadnego obszaru lub wciśnięto C.")

if __name__ == "__main__":
    main()