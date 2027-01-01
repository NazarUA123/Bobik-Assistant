package android.view

class InputDevice(private val rightAxis: Int) {
    fun getMotionRange(axis: Int) = axis.takeIf { it == rightAxis }

    companion object {
        const val SOURCE_JOYSTICK = 0x01000010
    }
}

class MotionEvent(
    private val y: Float,
    private val ry: Float,
    private val rz: Float,
    val device: InputDevice?,
    val source: Int = InputDevice.SOURCE_JOYSTICK
) {
    fun getAxisValue(axis: Int) = when (axis) {
        AXIS_Y -> y
        AXIS_RY -> ry
        AXIS_RZ -> rz
        else -> 0f
    }

    companion object {
        const val AXIS_X = 0
        const val AXIS_Y = 1
        const val AXIS_Z = 11
        const val AXIS_RX = 12
        const val AXIS_RY = 13
        const val AXIS_RZ = 14
    }
}
