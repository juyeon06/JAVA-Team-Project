package JAVATEAM;
import javax.swing.*;
import java.awt.*;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.List;

/**
 * MAIN_RECENT (P2, 선택) - 최근 검색어
 * 최근에 검색한 키워드 상위 5개를 보여주고, 클릭하면 MAIN_SEARCH 로 바로 검색한다.
 * history.dat 파일에 저장한다. (단독 실행 가능: java MAIN_RECENT)
 */
public class Recent extends JFrame {
    private static final Path FILE = Paths.get("history.dat");
    private static final int KEEP = 20;
    private final JPanel box = new JPanel();

    public Recent() {
        super("최근 검색어");
        setDefaultCloseOperation(DISPOSE_ON_CLOSE);
        box.setLayout(new BoxLayout(box, BoxLayout.Y_AXIS));
        box.setBorder(BorderFactory.createEmptyBorder(10, 10, 10, 10));

        setLayout(new BorderLayout());
        JLabel title = new JLabel("  최근 검색어 TOP 5 (클릭하면 바로 검색)");
        title.setBorder(BorderFactory.createEmptyBorder(10, 0, 0, 0));
        add(title, BorderLayout.NORTH);
        add(new JScrollPane(box), BorderLayout.CENTER);

        // 다른 창에서 검색하고 돌아오면 목록을 새로 고침
        addWindowListener(new WindowAdapter() {
            @Override public void windowActivated(WindowEvent e) { refresh(); }
        });
        refresh();
        setSize(320, 320);
        setLocationRelativeTo(null);
    }

    public void refresh() {
        box.removeAll();
        List<String> recent = load(5);
        if (recent.isEmpty()) box.add(new JLabel("(최근 검색 기록이 없습니다)"));
        for (String kw : recent) {
            JButton b = new JButton(kw);
            b.setAlignmentX(Component.LEFT_ALIGNMENT);
            b.setMaximumSize(new Dimension(Integer.MAX_VALUE, 32));
            b.addActionListener(e -> Mainframe.open(kw));
            box.add(b);
            box.add(Box.createVerticalStrut(6));
        }
        box.revalidate();
        box.repaint();
    }

    /** 최근순 n개 */
    public static List<String> load(int n) {
        List<String> all = new ArrayList<>();
        try {
            if (Files.exists(FILE)) all = Files.readAllLines(FILE, StandardCharsets.UTF_8);
        } catch (IOException ignore) { }
        return all.size() > n ? new ArrayList<>(all.subList(0, n)) : all;
    }

    /** 같은 키워드는 맨 앞으로 옮기고 최대 KEEP개만 저장 */
    public static void record(String keyword) {
        List<String> all = load(KEEP);
        all.remove(keyword);
        all.add(0, keyword);
        try {
            Files.write(FILE, all.subList(0, Math.min(all.size(), KEEP)), StandardCharsets.UTF_8);
        } catch (IOException ignore) { }
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new Recent().setVisible(true));
    }
}
