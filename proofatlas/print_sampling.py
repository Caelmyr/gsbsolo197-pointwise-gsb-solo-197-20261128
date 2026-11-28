"""Native observations for two-stage printed sample cards and returned receipts."""
import numpy as np

from .colour import luminance_from_frame
from .cover import share
from .spatial import image_points, rectangle
from .values import InputError, integer, rounded, sequence, text_value, value_range


def box_for(frame,options):
    height,width=frame.shape
    bounds=options.get("points") or [[width*.17,height*.18],[width*.83,height*.82]]
    yy,xx=rectangle(bounds,frame.shape)
    return [int(xx.start),int(yy.start),int(xx.stop)-1,int(yy.stop)-1]


def box_members(shape,bounds):
    left,top,right,bottom=bounds
    mask=np.zeros(shape,dtype=bool)
    mask[top:bottom+1,left:right+1]=True
    return mask,[[left,top],[right,top],[right,bottom],[left,bottom]]


def checked_box(frame,raw):
    left,top,right,bottom=sequence(raw,"Saved detector bounds",4,4)
    height,width=frame.shape
    left=integer(left,"Original left",0,width-1)
    top=integer(top,"Original top",0,height-1)
    right=integer(right,"Original right",left,width-1)
    bottom=integer(bottom,"Original bottom",top,height-1)
    return [left,top,right,bottom]


def same_grid(current,reference):
    if current.shape!=reference.shape or current.metadata.orientation!=reference.metadata.orientation:
        raise InputError("Use the same proof detector orientation and raster.")
    if abs(current.metadata.mm_per_pixel/reference.metadata.mm_per_pixel-1)>.005:
        raise InputError("Use the original detector spacing of the registered proof.")


def scope_planes(frame,bounds):
    scope,outline=box_members(frame.shape,bounds)
    light,valid=luminance_from_frame(frame)
    return scope,outline,light,scope&valid


def coverage(scope,observed):
    return {"window_pixels":int(scope.sum()),"observed_pixels":int(observed.sum()),
            "original_coverage":share(observed.sum(),scope.sum())}


def native_pixel(frame,light,x,y):
    measured=bool(frame.valid[y,x])
    return {"x":x,"y":y,"original":measured,"rgb":frame.rgb[y,x].astype(int).tolist() if measured else None,
            "linear_light":float(light[y,x]) if measured else None}


def linear_codes(samples,locations):
    coordinates=np.arange(len(samples))
    return np.column_stack([np.interp(locations,coordinates,samples[:,c]) for c in range(3)])


def interp_weights(location,count):
    """Bracketing indices and linear interpolation weights at one grid coordinate."""
    if count==1:
        return (0,0,0.0,0.0)
    position=min(max(float(location),0.0),count-1)
    low=int(np.floor(position))
    high=min(low+1,count-1)
    upper=position-low
    return low,high,1.0-upper,upper


def overview_sources(first,second,measured):
    """Original columns that still carry non-zero weight after both linear passes."""
    cells=[]
    for cell,grid_coordinate in enumerate(second,1):
        stage_a,stage_b,wa,wb=interp_weights(grid_coordinate,len(first))
        combined={}
        for stage_index,stage_weight in ((stage_a,wa),(stage_b,wb)):
            if stage_weight<=0.0:
                continue
            low,high,wl,wh=interp_weights(first[stage_index],len(measured))
            for original_column,original_weight in ((low,wl),(high,wh)):
                weight=stage_weight*original_weight
                if weight<=0.0:
                    continue
                combined[original_column]=combined.get(original_column,0.0)+weight
        sources=[]
        for original_column in sorted(combined):
            sources.append({
                "original_x":int(original_column),
                "weight":rounded(combined[original_column],6),
                "measured":bool(measured[original_column]),
            })
        cells.append({"cell":cell,"sources":sources,
                      "fully_original_supported":all(item["measured"] for item in sources)})
    return cells


def registered_sites(frame,bounds,raw):
    left,top,right,bottom=bounds
    width=right-left
    y=round(top+(bottom-top)*.68)
    defaults=[[round(left+width*p),y] for p in (.41,.56)]
    values=np.rint(image_points(raw or defaults,frame.shape,"Printed proof receipt cells",2,2)).astype(int)
    if len({tuple(p) for p in values})!=2 or any(not(left<=x<=right and top<=y<=bottom) for x,y in values):
        raise InputError("Use two distinct native proof receipt cells inside the scope.")
    return [[int(x),int(y)] for x,y in values]


def geometry(bounds,options):
    left,top,right,bottom=bounds
    middle=(top+bottom)//2
    row=integer(options.get("source_row",middle),"Native original reference row",top,bottom)
    start=round(left+(right-left)*.34)
    raw=options.get("first_stage") or [start+.5,start+1.5,start+4.5,start+5.5]
    first=[value_range(v,"First-pass original column",left,right)
           for v in sequence(raw,"First-pass original columns",2,24)]
    if first!=sorted(set(first)):
        raise InputError("The first-pass columns need a unique original order.")
    positions=options.get("second_stage") or [.5,len(first)-1.5]
    second=[value_range(v,"Second-pass grid coordinate",0,len(first)-1)
            for v in sequence(positions,"Two second-pass cells",2,2)]
    native=[integer(v,"Native detail column",left,right)
            for v in sequence(options.get("native_detail") or [start,start+1],"Two native detail columns",2,2)]
    if len(set(native))!=2:
        raise InputError("Use separate original detail columns.")
    return row,[float(v) for v in first],[float(v) for v in second],[int(v) for v in native]

def overview_cells(ledger,sites):
    cells=[]
    for record,(x,y) in zip(ledger,sites,strict=True):
        cells.append({
            "cell":record["cell"],"site_x":x,"site_y":y,
            "two_pass_sources":record["sources"],
            "fully_original_supported":record["fully_original_supported"],
        })
    return cells


def native_cells(frame,light,detail,sites):
    """The native archive reads each cell straight from its original position."""
    cells=[]
    for cell,(x,(_,y)) in enumerate(zip(detail,sites,strict=True),1):
        reading=native_pixel(frame,light,x,y)
        cells.append({
            "cell":cell,"site_x":x,"site_y":y,
            "original_x":x,"original_y":y,"original_code":reading["rgb"],
            "linear_light":reading["linear_light"],"measured":reading["original"],
            "fully_original_supported":reading["original"],
        })
    return cells


def cell_selection(plane,cells,sites):
    for record,(x,y) in zip(cells,sites,strict=True):
        if record["fully_original_supported"]:
            plane[y,x]=True


def sample_ledger(frame,options):
    bounds=box_for(frame,options)
    scope,outline,light,measured=scope_planes(frame,bounds)
    row,first,second,detail=geometry(bounds,options)
    destinations=registered_sites(frame,bounds,options.get("receipt_sites"))
    label=text_value(options.get("worksheet_label","Sample proof"),"Proof note",60)
    mode=options.get("proof_mode","overview")
    if mode not in ("overview","native-detail"):
        raise InputError("Choose the overview or native detail.")
    middle=linear_codes(frame.rgb[row],first)
    overview=linear_codes(middle,second)
    centers=np.interp(second,np.arange(len(first)),first).tolist()
    records=[native_pixel(frame,light,x,row) for x in detail]
    preview=overview if mode=="overview" else frame.rgb[row,detail]
    row_support=measured[row]
    source_ledger=overview_sources(first,second,row_support)
    if mode=="overview":
        cells=overview_cells(source_ledger,destinations)
        ledger_legend="Two-pass overview: a cell is originally supported only when every non-zero-weight original source is measured."
    else:
        cells=native_cells(frame,light,detail,destinations)
        ledger_legend="Native detail archive: each cell is read directly from its own original detector position and code."
    supported_cells=sum(1 for item in cells if item["fully_original_supported"])
    fully_supported=supported_cells==len(cells)
    decision={
        "usable":fully_supported,
        "supported_cells":supported_cells,"print_cells":len(cells),
        "reason":("Every printed cell retains measured original support through the adopted sampling."
                  if fully_supported else
                  "At least one cell draws on an unmeasured original source, so this run cannot verify the full printed quantity."),
    }
    marked=np.zeros(frame.shape,dtype=bool)
    cell_selection(marked,cells,destinations)
    return {
        "title":"Print sampling ledger","annotation":outline,
        "statistics":{**coverage(scope,measured),"print_cells":len(destinations),
                      "fully_supported_cells":supported_cells,
                      "preview_mean_code":rounded(np.mean(preview),8)},
        "ordinary_sampling":{"intermediate_rgb":middle.tolist(),"overview_preview_rgb":overview.tolist(),
                             "composed_original_centers":centers,"native_detail":records,
                             "selected_preview_rgb":preview.tolist()},
        "cell_evidence":cells,
        "decision":decision,
        "guidance":{"worksheet_label":label,"proof_mode":mode,"bounds_xyxy":bounds,"grid":list(frame.shape),
                    "orientation":frame.metadata.orientation,"source_scale_mm":frame.metadata.mm_per_pixel,
                    "source_row":row,"first_stage":first,"second_stage":second,"native_detail":detail,
                    "receipt_sites":destinations},
        "legend":ledger_legend,
    }, {"main":np.where(measured,light,np.nan),"support":measured,"selection":marked,"uncertain":scope&~measured}


def archived_cell(guide,cell):
    cells=(guide or {}).get("cell_evidence")
    if not cells:
        return None
    match=next((entry for entry in cells if entry.get("cell")==cell),None)
    return match if isinstance(match,dict) else None


def printed_proof(frame,options):
    guide=options.get("proof_finding")
    if guide:
        if guide.get("grid")!=list(frame.shape) or guide.get("orientation")!=frame.metadata.orientation:
            raise InputError("Choose the registered receipt with the same report raster.")
        if abs(float(guide.get("source_scale_mm",0))/frame.metadata.mm_per_pixel-1)>.005:
            raise InputError("Use the saved proof detector scale.")
    bounds=checked_box(frame,guide["bounds_xyxy"]) if guide else box_for(frame,options)
    scope,outline,light,measured=scope_planes(frame,bounds)
    sites=registered_sites(frame,bounds,(guide or options).get("receipt_sites"))
    cells=[]
    marked=np.zeros(frame.shape,dtype=bool)
    for index,(x,y) in enumerate(sites,1):
        proof=native_pixel(frame,light,x,y)
        preview=frame.rgb[y,x].astype(int).tolist()
        archived=archived_cell(guide,index)
        archive_supported=bool(archived and archived.get("fully_original_supported")) if archived else False
        cell={
            "cell":index,**proof,"printed_rgb":preview,
            "archived_proof_mode":guide.get("proof_mode") if guide else None,
            "archived_fully_supported":archive_supported,
            "archived_sources":archived.get("two_pass_sources") if archived else None,
            "archived_original_position":([archived.get("original_x"),archived.get("original_y")]
                                          if archived and "original_x" in archived else None),
            "archived_original_code":archived.get("original_code") if archived else None,
        }
        # Actual printed support and the saved original claim are checked independently;
        # equal printed codes never substitute for measured original evidence.
        cell["fully_original_supported"]=bool(proof["original"]) and archive_supported
        cells.append(cell)
        marked[y,x]=cell["fully_original_supported"]
    known=[v["linear_light"] for v in cells if v["original"]]
    supported=sum(1 for v in cells if v["fully_original_supported"])
    has_guide=bool(guide)
    fully_supported=has_guide and supported==len(cells)
    if not has_guide:
        reason="Open the actually saved sample proof to import its original support claim."
    elif fully_supported:
        reason="Each printed cell is measured here and traces to fully measured original sources in the saved archive."
    else:
        reason="A printed cell is unmeasured here or its saved archive lacks complete original support; matching codes alone do not prove the original site."
    decision={"usable":fully_supported,"supported_cells":supported,"print_cells":len(cells),
              "archive_attached":has_guide,"reason":reason}
    return {
        "title":"Printed proof receipt","annotation":outline,"native_printed_cells":cells,
        "statistics":{**coverage(scope,measured),"printed_cells":len(cells),
                     "claimed_print_cells":len(known),"actual_claimed_light":rounded(np.mean(known),8) if known else None,
                     "fully_supported_cells":supported,
                     "printed_mean_code":rounded(np.mean([v["printed_rgb"] for v in cells]),8)},
        "decision":decision,
        "legend":"Separately reads the returned printed pixels and the original evidence claim attached to each; numeric equality never stands in for measured support.",
    }, {"main":np.where(measured,light,np.nan),"support":measured,"selection":marked,"uncertain":scope&~measured}


def native_proof_row(frame,options):
    bounds=box_for(frame,options)
    left,top,right,bottom=bounds
    y=integer(options.get("row",(top+bottom)//2),"Native receipt row",top,bottom)
    scope,outline,light,measured=scope_planes(frame,[left,y,right,y])
    return {
        "title":"Native proof row","annotation":outline,"statistics":coverage(scope,measured),
        "profile":[native_pixel(frame,light,x,y) for x in range(left,right+1)],
        "legend":"Shows original detector values with independent acquisition support.",
    }, {"main":np.where(measured,light,np.nan),"support":measured,"selection":measured,"uncertain":scope&~measured}
