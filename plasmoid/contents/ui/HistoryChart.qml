pragma ComponentBehavior: Bound
import QtQuick

Rectangle {
    id: graph
    radius: 13
    color: "#111D28"
    border.color: "#405265"
    property var series: ({points:[], low:0, high:1, begin:0, end:1, unit:"GB", count:0})
    property var pointed: null
    readonly property real leftEdge: 86
    readonly property real plotWidth: Math.max(1,width-leftEdge-22)
    readonly property real plotHeight: height-86
    function xAt(t: real): real { return leftEdge+plotWidth*(t-series.begin)/(series.end-series.begin) }
    function yAt(v: real): real {
        return 48+plotHeight*(1-(v-series.low)/Math.max(.000001,series.high-series.low))
    }
    function date(t: real): string { return Qt.formatDateTime(new Date(t*1000),"dd/MM/yy") }
    function amount(v: real): string { return v.toLocaleString(Qt.locale("es_ES"),"f",2)+" "+series.unit }
    onSeriesChanged: { pointed=null; plot.requestPaint() }
    Text {
        anchors.centerIn: parent
        width: parent.width-40
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        text: "Recopilando datos para mostrar la evolución"
        color: "#C9D3DC"; font.pixelSize: 16
        visible: graph.series.count<2
    }
    Canvas {
        id: plot
        anchors.fill: parent
        visible: graph.series.count>=2
        onPaint: {
            const c=getContext("2d")
            c.clearRect(0,0,width,height)
            const s=graph.series, pts=s.points, x0=graph.leftEdge, w=graph.plotWidth
            const floor=48+graph.plotHeight
            c.font="13px sans-serif"
            c.fillStyle="#67DEAD"
            c.fillText("MÍN  "+graph.amount(s.min),18,25)
            c.fillStyle="#FAD265"
            c.fillText("MÁX  "+graph.amount(s.max),width/2,25)
            c.fillStyle="#C4CFDA"
            c.strokeStyle="#30404D"; c.lineWidth=1
            for(let i=0;i<5;i++){
                const v=s.low+(s.high-s.low)*i/4, y=graph.yAt(v)
                c.beginPath(); c.moveTo(x0,y); c.lineTo(x0+w,y); c.stroke()
                c.fillText(Number(v).toLocaleString(Qt.locale("es_ES"),"f",2),9,y+4,x0-16)
            }
            for(let j=0;j<=4;j++)
                c.fillText(graph.date(s.begin+(s.end-s.begin)*j/4),x0+w*j/4-40,height-12)
            const gradient=c.createLinearGradient(0,48,0,floor)
            gradient.addColorStop(0,"#664FCF9C")
            gradient.addColorStop(1,"#054FCF9C")
            c.strokeStyle="#61DFAC"; c.lineWidth=2; c.lineJoin="round"
            for(let i=0;i<pts.length;){
                if(pts[i][1]===null){i++;continue}
                const start=graph.xAt(pts[i][0])
                let x=start, y=graph.yAt(pts[i][1])
                c.beginPath(); c.moveTo(x,y)
                do {
                    x=graph.xAt(pts[i][0]); y=graph.yAt(pts[i][1])
                    c.lineTo(x,y); i++
                } while(i<pts.length && pts[i][1]!==null && pts[i][0]-pts[i-1][0]<=1.55* Math.max(pts[i][2],pts[i-1][2]))
                c.stroke()
                if(start===x){
                    c.fillStyle="#61DFAC"; c.fillRect(x-2,y-2,4,4)
                } else {
                    c.lineTo(x,floor); c.lineTo(start,floor); c.closePath()
                    c.fillStyle=gradient; c.fill()
                }
            }
        }
    }
    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        onExited: graph.pointed=null
        onPositionChanged: mouse => {
            const s=graph.series, p=s.points
            if(s.count<2) return
            let a=0,b=p.length
            while(a<b){
                const m=(a+b)>>1
                if(graph.xAt(p[m][0])<mouse.x) a=m+1
                else b=m
            }
            if(a>0 && (a===p.length || mouse.x-graph.xAt(p[a-1][0])<graph.xAt(p[a][0])-mouse.x)) a--
            graph.pointed=p[a][1]!==null && Math.abs(mouse.x-graph.xAt(p[a][0]))<10 ? p[a] : null
        }
    }
    Rectangle {
        visible: !!graph.pointed
        width: 9; height: 9; radius: 5; color: "#FFD34D"
        x: graph.pointed ? graph.xAt(graph.pointed[0])-4 : 0
        y: graph.pointed ? graph.yAt(graph.pointed[1])-4 : 0
        Rectangle {
            x: Math.min(graph.width-parent.x-width-6,Math.max(-parent.x+6,-width/2))
            y: -40; width: info.implicitWidth+20; height: 32
            color: "#081018"; border.color: "#BEA24F"; radius: 7
            Text {
                id: info; anchors.centerIn: parent; font.pixelSize: 13; color: "#F5F7FA"
                text: graph.pointed ? Qt.formatDateTime(new Date(graph.pointed[0]*1000),"dd/MM/yyyy HH:mm")+
                    "   ·   "+graph.amount(graph.pointed[1]) : ""
            }
        }
    }
}
