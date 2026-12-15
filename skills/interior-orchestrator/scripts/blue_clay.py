"""Blue clay furniture and hosted opening parts in local millimetres."""
from furniture_library import validate_parts
from white_details import part


def furnish(item):
    """Apply the v7 default forms, keeping explicit asset choices intact."""
    family = item['furniture_type']
    _, _, w, d = item['rect']
    if item['facing'] in ('east', 'west'):
        w, d = d, w
    h = item['height_mm']
    pieces = []
    if family == 'sofa':
        arm = min(.075*w, .18*d)
        pieces.append(part('recessed base', [.035*w, .05*d, .93*w, .9*d], 0, .34*h, 'accent', radius=16))
        for x in (0, w-arm):
            pieces.append(part('padded arm', [x, 0, arm, d], .05*h, .76*h, 'upholstery', radius=24, bevel_mm=18))
        pieces.append(part('back shell', [arm, .86*d, w-2*arm, .14*d], .28*h, .69*h, 'accent', radius=14))
        count = max(1, min(4, round(w/820)))
        bay = (w-2*arm)/count
        for i in range(count):
            x = arm + (i+.01)*bay
            seat = [x, .01*d, .98*bay, .72*d]
            pieces.extend([
                part('tailored seat', seat, .32*h, .23*h, 'upholstery', 'cushion', squareness=.25),
                part('seat piping', seat, .32*h, .23*h, 'upholstery', 'piping', plane='xy', squareness=.25),
                part('tailored back', [x, .68*d, .98*bay, .21*d], .49*h, .51*h,
                     'upholstery', 'cushion', squareness=.29, lean=.12)])
        item['refinement'] = 'living-tailored-sofa'
    elif family == 'bed':
        pieces = [
            part('bed base', [.025*w, .02*d, .95*w, .95*d], 0, .20*h, 'metal', radius=24),
            part('frame', [0, 0, w, d], .20*h, .16*h, 'accent', radius=32, bevel_mm=12),
            part('headboard', [0, .94*d, w, .06*d], .36*h, .64*h, 'accent', radius=18, bevel_mm=14),
            part('fitted duvet', [.012*w, .008*d, .976*w, .932*d], .36*h, .39*h,
                 'bedding', radius=min(w,d)*.042, bevel_mm=26)]
        for x in (.08, .54):
            pieces.append(part('soft pillow', [x*w, .705*d, .38*w, .23*d], .74*h, .26*h,
                               'upholstery', 'cushion', squareness=.48, lean=.08))
        item['refinement'] = 'bedding'
    elif family in ('table', 'coffee_table', 'desk'):
        coffee = family == 'coffee_table'
        thickness = min(42, h*.09)
        radius = min(w,d)*(.17 if coffee else .115)
        pieces.append(part('rounded top', [0,0,w,d], h-thickness, thickness, 'tabletop', radius=radius))
        foot = min(76, min(w,d)*.095)
        for x in (.12, .88):
            for y in (.16, .84):
                pieces.append(part('round leg', [x*w-foot/2, y*d-foot/2, foot, foot], 0,
                                   h-thickness, 'metal', 'oval'))
        item['refinement'] = 'living-slim-table' if coffee else 'rounded-table'
    elif family == 'chair':
        pieces = [
            part('padded seat', [.03*w,.02*d,.94*w,.88*d], .45*h, .13*h, 'upholstery', radius=.12*w, bevel_mm=18),
            part('padded back', [.06*w,.79*d,.88*w,.21*d], .54*h, .46*h,
                 'upholstery', 'cushion', squareness=.31, lean=.14)]
        foot = min(w,d)*.085
        for x in (.14, .86):
            for y in (.14, .81):
                pieces.append(part('round leg', [x*w-foot/2, y*d-foot/2, foot, foot], 0, .45*h,
                                   'metal', 'cone', top_ratio=1.15))
        item['refinement'] = 'padded-chair'
    elif family == 'cabinet_front':
        # Recess the toe kick and retain the project countertop and individual front seams.
        pieces = item['parts']
        for p in pieces:
            if p['name'] == 'plinth':
                p['rect'] = [.05*w, .13*d, .90*w, .81*d]
                p['role'] = 'metal'
            elif p['name'] in ('door', 'carcass'):
                p['role'] = 'cabinet'
        item['refinement'] = 'flat-cabinet'
    else:
        return item
    item['parts'] = validate_parts(item, pieces)
    if item['mode'] == 'basic':
        item['mode'] = 'refined-basic'
    return item


def opening_parts(opening, wall, limit):
    """Build once at full height, then clip each piece to the camera's cut plane."""
    w, d, h = opening['width'], wall['thickness'], opening['height']
    sill = opening.get('sill', 0)
    frame = min(68, w*.08, h*.08)
    pieces = []

    def add(name, x, y, width, depth, z, height, role):
        height = min(height, limit-sill-z)
        if height > 0:
            pieces.append(part(name, [x,y,width,depth], sill+z, height, role, bevel_mm=1))

    if opening['kind'] == 'window':
        depth = min(88, d*.7)
        for x in (0, w-frame):
            add('mullion', x, (d-depth)/2, frame, depth, 0, h, 'window_frame')
        add('mullion', (w-frame)/2, (d-depth)/2, frame, depth, frame, h-2*frame, 'window_frame')
        for z in (0, h-frame):
            add('rail', frame, (d-depth)/2, w-2*frame, depth, z, frame, 'window_frame')
        for x in (frame, (w+frame)/2):
            add('pane', x, d*.46, (w-3*frame)/2, d*.08, frame, h-2*frame, 'window_pane')
    else:
        for x in (0, w-frame):
            add('jamb', x, 0, frame, d, 0, h, 'trim')
        add('lintel', frame, 0, w-2*frame, d, h-frame, frame, 'trim')
        count = 2 if opening['kind']=='sliding' else 1
        bay = (w-2*frame)/count
        for i in range(count):
            x = frame + i*bay
            center = (.5 if count==1 else (.34 if i==0 else .66))*d
            half = min(21, d*.12)
            gap = min(4, frame*.1)
            add('leaf', x+gap, center-half, bay-2*gap, 2*half, gap, h-frame-2*gap, 'door')
            z = min(1000, h*.48)
            grip = min(145, bay*.27)
            for sign in (-1, 1):
                side = center+sign*half
                if count==1:
                    reach = min(45, d*.25)
                    add('rose', x+.88*bay, min(side, side+sign*reach), grip*.16, reach, z, grip*.16, 'trim')
                    add('lever', x+.88*bay-grip*.84, side+sign*reach-grip*.08, grip, grip*.16, z, grip*.16, 'trim')
                else:
                    add('pull', x+bay*(.80 if i==0 else .15), side-.025*d, .05*bay, .05*d, z-grip/2, grip, 'trim')
    return pieces
