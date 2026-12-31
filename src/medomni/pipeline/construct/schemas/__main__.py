from medomni.pipeline.construct.schemas import write

for p in write():
    print(p.name)
