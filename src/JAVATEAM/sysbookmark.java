package JAVATEAM;
import javax.swing.*;
import javax.swing.table.DefaultTableModel;
import java.awt.*;
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.List;

/** SYS_BOOKMARK (P3, 선택): 관심 매물 저장 - bookmark.dat 파일로 관리 */
public class sysbookmark {
    private static final Path FILE = Paths.get("bookmark.dat");

    public static List<product> load() {
        List<product> list = new ArrayList<>();
        try {
            if (!Files.exists(FILE)) return list;
            for (String line : Files.readAllLines(FILE, StandardCharsets.UTF_8)) {
                String[] p = line.split("\t", -1);
                if (p.length < 6) continue;
                try {
                    list.add(new product(
                    		p[0],
                    	    p[1],
                    	    p[2],
                    	    Integer.parseInt(p[3]),
                    	    p[4],
                    	    p[5],
                    	    Long.parseLong(p[6])
                    ));
                } catch (NumberFormatException ignore) { }
            }
        } catch (IOException ignore) { }
        return list;
    }

    private static void save(List<product> list) {
        List<String> lines = new ArrayList<>();
        for (product p : list)
            lines.add(String.join("\t", clean(p.platform()), clean(p.name()), String.valueOf(p.price()),
                    clean(p.status()), clean(p.url()), String.valueOf(p.time())));
        try { Files.write(FILE, lines, StandardCharsets.UTF_8); } catch (IOException ignore) { }
    }

    private static String clean(String s) { return s == null ? "" : s.replaceAll("[\\t\\r\\n]", " "); }

    /** 이미 저장된 매물이면 false */
    public static boolean add(product p) {
        List<product> list = load();
        for (product q : list) {
            boolean same = !p.url().isEmpty() ? q.url().equals(p.url())
                    : q.platform().equals(p.platform()) && q.name().equals(p.name()) && q.price() == p.price();
            if (same) return false;
        }
        list.add(p);
        save(list);
        return true;
    }

    public static void showDialog(JFrame owner) {
        JDialog d = new JDialog(owner, "관심 매물 목록", true);
        List<product> list = load();
        DefaultTableModel m = new DefaultTableModel(new String[]{"상품명", "가격(원)", "등록일"}, 0) {
            @Override public boolean isCellEditable(int r, int c) { return false; }
        };
        for (product p : list)
            m.addRow(new Object[]{p.platform(), p.name(), String.format("%,d", p.price()), p.dateText()});
        JTable table = new JTable(m);

        JButton open = new JButton("링크 열기");
        JButton del = new JButton("삭제");
        JButton close = new JButton("닫기");
        open.addActionListener(e -> {
            int r = table.getSelectedRow();
            if (r < 0 || list.get(r).url().isEmpty()) return;
            try { Desktop.getDesktop().browse(URI.create(list.get(r).url())); }
            catch (Exception ex) { JOptionPane.showMessageDialog(d, "링크를 열 수 없습니다."); }
        });
        del.addActionListener(e -> {
            int r = table.getSelectedRow();
            if (r < 0) return;
            list.remove(r);
            m.removeRow(r);
            save(list);
        });
        close.addActionListener(e -> d.dispose());

        JPanel btns = new JPanel(new FlowLayout(FlowLayout.RIGHT));
        btns.add(open); btns.add(del); btns.add(close);
        d.add(new JScrollPane(table), BorderLayout.CENTER);
        d.add(btns, BorderLayout.SOUTH);
        d.setSize(700, 400);
        d.setLocationRelativeTo(owner);
        d.setVisible(true);
    }
}
