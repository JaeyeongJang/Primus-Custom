"""Exercise the graph with pointer input, using the grid as a ruler."""
from playwright.sync_api import expect


def dot_motion(page, index, target):
    page.locator('#stepPlot').scroll_into_view_if_needed()
    # An over-limit value after a mode change starts at the visible edge.
    # Measured curves can also extend the grid beyond the normal axis.
    return page.locator(f'.stageBar[data-step="{index}"] .stageDot').evaluate("""(dot,t)=>{
        const box=dot.getBoundingClientRect()
        const x=Math.round(box.left+box.width/2),y=Math.round(box.top+box.height/2)
        const hit=document.elementFromPoint(x,y)
        // A narrow bar can paint its circle across another hit box.
        // Verify the selected index and value after the actual gesture.
        if(hit!==dot&&!(dot.parentNode.classList.contains('packed')&&hit?.closest('.stageBar')))
            throw Error('unreachable target')
        const [unit,zero,...ticks]=document.querySelectorAll('#stepGrid text')
        const max=ticks.at(-1),scale=Number(max.textContent)
        const px=(zero.getAttribute('y')-max.getAttribute('y'))/scale
        const start=Math.min(scale,draft.timeline.rows[+dot.parentNode.dataset.step].v[0])
        return [x,y,Math.round((start-t)*px),val('top'),unit.textContent]
    }""", target)


def move_target(page, index, target, dx=-60):
    x,y,dy,_,_=dot_motion(page,index,target)
    # Diagonal pointer movement on the dot must not change the timings.
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+dx,y+dy,steps=8)
    page.mouse.up()
    expect(page.locator(f'#r{index}_0')).to_have_value(f'{target:g}')
