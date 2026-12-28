// Independent Android runtime implementation. Each instance models a cold start.
public final class Sensor {
    private int level = 5;
    private boolean online = true;

    char step(char op) {
        switch (op) {
            case 'D': online = false; break;
            case 'C': online = true; break;
            case '+': if (online && level < 6) level++; break;
            case '-': if (online && level > 4) level--; break;
            case 'R': break;
            default: return '?';
        }
        return online ? (char) ('0' + level) : '_';
    }

    public static void main(String[] args) {
        Sensor sensor = new Sensor();
        for (char op : args[0].toCharArray()) System.out.print(sensor.step(op));
        System.out.println();
    }
}
