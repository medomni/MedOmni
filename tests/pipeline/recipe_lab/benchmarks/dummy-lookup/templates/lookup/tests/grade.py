try:
    ok = abs(float(open("/workspace/answer.txt").read()) - float(open("/tests/answer.txt").read())) < 0.01
except Exception:
    ok = False
open("/logs/verifier/reward.txt", "w").write(str(int(ok)))
