"""Compare equally sized RGBA images under a binary edit mask (white = editable)."""
import sys,json
from PIL import Image,ImageChops
original,candidate,mask=[Image.open(x) for x in sys.argv[1:4]]
if len({original.size,candidate.size,mask.size})!=1: raise ValueError('size mismatch')
if mask.mode not in ('1','L'): raise ValueError('use 1-bit or grayscale binary mask')
mask=mask.convert('L')
if sum(mask.histogram()[1:255]) or 0 in (mask.histogram()[0],mask.histogram()[255]):
    raise ValueError('need both protected black and editable white')
original,candidate=original.convert('RGBA'),candidate.convert('RGBA')
def compare(im):
    delta=ImageChops.difference(original,im)
    r,g,b,a=delta.split()
    changed=ImageChops.lighter(ImageChops.lighter(r,g),ImageChops.lighter(b,a)).point(lambda v:255 if v else 0)
    inside=ImageChops.multiply(changed,mask)
    outside=ImageChops.subtract(changed,inside)
    return dict(inside=inside.histogram()[255],outside=outside.histogram()[255],outside_box=outside.getbbox())
print(json.dumps({'candidate':compare(candidate)}))
with open(sys.argv[4],'xb') as f:
    Image.composite(candidate,original,mask).save(f,format='PNG')
with Image.open(sys.argv[4]) as saved:
    result=compare(saved)
print(json.dumps({'saved':result}))
if result['outside'] or not result['inside']: sys.exit('review unchanged or leaked edit')

