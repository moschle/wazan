"""GPT2-FA (HooshvareLab, Apache-2.0) auf dem Halbvers-Datensatz feintunen, wie Persian-Poetry-Rhythm-Detection,
aber mit Teilung nach Gedicht und wenigen Epochen. Ausgabe: modell/ und test_genauigkeit.txt"""
import sys, time, random, torch
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from daten import ARBEIT, laden
from transformers import AutoTokenizer, AutoModelForSequenceClassification
OUT = ARBEIT / "modell"
EPOCHEN = int(sys.argv[1]) if len(sys.argv) > 1 else 2
torch.manual_seed(1)
mischer = random.Random(1)  # nur Reihenfolge der Trainingsbeispiele, reproduzierbar; nicht sicherheitsrelevant
dev = "mps" if torch.backends.mps.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained("HooshvareLab/gpt2-fa"); tok.pad_token = tok.eos_token
m = AutoModelForSequenceClassification.from_pretrained("HooshvareLab/gpt2-fa", num_labels=10)
m.config.pad_token_id = tok.pad_token_id; m.to(dev)
tr, te = laden()
opt = torch.optim.AdamW(m.parameters(), lr=3e-5, weight_decay=0.01)
B = 64; steps = EPOCHEN * (len(tr) // B)
sch = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1, (s + 1) / 300) * max(0.0, 1 - s / steps))
def batch(xs):
    e = tok([h for h, _ in xs], padding=True, truncation=True, max_length=40, return_tensors="pt")
    return {k: v.to(dev) for k, v in e.items()}, torch.tensor([y for _, y in xs], device=dev)
def pruefen():
    m.eval(); ok = 0
    with torch.no_grad():
        for i in range(0, len(te), 256):
            x, y = batch(te[i:i + 256]); ok += (m(**x).logits.argmax(-1) == y).sum().item()
    m.train(); return ok / len(te)
t0 = time.time(); s = 0
for ep in range(EPOCHEN):
    mischer.shuffle(tr)  # NOSONAR: Mischen für das Training, kein Sicherheitszweck
    for i in range(0, len(tr) - B + 1, B):
        x, y = batch(tr[i:i + B]); loss = m(**x, labels=y).loss
        loss.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0); opt.step(); sch.step(); opt.zero_grad(); s += 1
        if s % 200 == 0: print(f"ep {ep} schritt {s}/{steps} loss {loss.item():.3f} {time.time()-t0:.0f}s", flush=True)
    a = pruefen(); print(f"EPOCHE {ep} test {a:.4f}", flush=True)
    m.save_pretrained(OUT); tok.save_pretrained(OUT)
(OUT / "test_genauigkeit.txt").write_text(f"{a:.4f} (Teilung nach Gedicht, {len(te)} Halbverse)\n")
